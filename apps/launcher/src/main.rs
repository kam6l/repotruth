use std::env;
use std::ffi::c_void;
use std::fs::{self, File, OpenOptions};
use std::io::{self, BufRead, BufReader, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, ExitStatus, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const VERSION: &str = env!("CARGO_PKG_VERSION");
const DEFAULT_API_PORT: u16 = 8000;
const DEFAULT_WEB_PORT: u16 = 3000;
const DEFAULT_POSTGRES_PORT: u16 = 55432;
const DEFAULT_REDIS_PORT: u16 = 56379;
const READY_TIMEOUT: Duration = Duration::from_secs(90);
const DOCKER_TIMEOUT: Duration = Duration::from_secs(120);

static SHUTDOWN_REQUESTED: AtomicBool = AtomicBool::new(false);
static ANSI_COLORS_ENABLED: AtomicBool = AtomicBool::new(false);

#[cfg(windows)]
#[link(name = "Kernel32")]
unsafe extern "system" {
    fn SetConsoleCtrlHandler(
        handler: Option<unsafe extern "system" fn(u32) -> i32>,
        add: i32,
    ) -> i32;
    fn GetStdHandle(std_handle: u32) -> *mut c_void;
    fn GetConsoleMode(console_handle: *mut c_void, mode: *mut u32) -> i32;
    fn SetConsoleMode(console_handle: *mut c_void, mode: u32) -> i32;
}

#[cfg(windows)]
unsafe extern "system" fn console_control_handler(control_type: u32) -> i32 {
    // CTRL_C_EVENT, CTRL_BREAK_EVENT, CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT,
    // and CTRL_SHUTDOWN_EVENT should all request an orderly shutdown.
    if matches!(control_type, 0 | 1 | 2 | 5 | 6) {
        SHUTDOWN_REQUESTED.store(true, Ordering::SeqCst);
        return 1;
    }
    0
}

#[cfg(windows)]
fn configure_console() {
    unsafe {
        SetConsoleCtrlHandler(Some(console_control_handler), 1);
        let output_handle = GetStdHandle(-11_i32 as u32);
        let mut mode = 0_u32;
        if !output_handle.is_null()
            && output_handle as isize != -1
            && GetConsoleMode(output_handle, &mut mode) != 0
            && SetConsoleMode(output_handle, mode | 0x0004) != 0
        {
            ANSI_COLORS_ENABLED.store(true, Ordering::SeqCst);
        }
    }
}

#[cfg(not(windows))]
fn configure_console() {
    ANSI_COLORS_ENABLED.store(env::var_os("NO_COLOR").is_none(), Ordering::SeqCst);
}

#[derive(Clone)]
struct Logger {
    started: Instant,
    file: Arc<Mutex<File>>,
    path: PathBuf,
    redactions: Arc<Mutex<Vec<(String, String)>>>,
}

impl Logger {
    fn new() -> Result<Self, String> {
        let base = env::var_os("LOCALAPPDATA")
            .map(PathBuf::from)
            .unwrap_or_else(env::temp_dir)
            .join("ProofLayer")
            .join("logs");
        fs::create_dir_all(&base).map_err(|error| {
            format!("Could not create log directory {}: {error}", base.display())
        })?;
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_secs();
        let path = base.join(format!("launcher-{timestamp}-{}.log", std::process::id()));
        let file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&path)
            .map_err(|error| format!("Could not open log file {}: {error}", path.display()))?;
        Ok(Self {
            started: Instant::now(),
            file: Arc::new(Mutex::new(file)),
            path,
            redactions: Arc::new(Mutex::new(Vec::new())),
        })
    }

    fn add_redaction(&self, value: impl Into<String>, replacement: impl Into<String>) {
        let value = value.into();
        if value.is_empty() {
            return;
        }
        if let Ok(mut redactions) = self.redactions.lock() {
            let replacement = replacement.into();
            for variant in path_redaction_variants(&value) {
                redactions.push((variant, replacement.clone()));
            }
        }
    }

    fn sanitize(&self, message: &str) -> String {
        let mut sanitized = message.to_string();
        if let Ok(redactions) = self.redactions.lock() {
            for (value, replacement) in redactions.iter() {
                sanitized = sanitized.replace(value, replacement);
            }
        }
        sanitized
    }

    fn line(&self, level: &str, message: impl AsRef<str>) {
        let elapsed = self.started.elapsed().as_secs_f32();
        let safe_message = self.sanitize(message.as_ref());
        let rendered = format!("[{elapsed:>7.1}s] [{level:<5}] {safe_message}");
        let color = match level {
            "OK" => "\x1b[32m",
            "WARN" => "\x1b[33m",
            "ERROR" => "\x1b[31m",
            "API" => "\x1b[36m",
            "WEB" => "\x1b[35m",
            _ => "\x1b[90m",
        };
        if ANSI_COLORS_ENABLED.load(Ordering::SeqCst) {
            println!("{color}{rendered}\x1b[0m");
        } else {
            println!("{rendered}");
        }
        if let Ok(mut file) = self.file.lock() {
            let _ = writeln!(file, "{rendered}");
            let _ = file.flush();
        }
    }

    fn info(&self, message: impl AsRef<str>) {
        self.line("INFO", message);
    }

    fn ok(&self, message: impl AsRef<str>) {
        self.line("OK", message);
    }

    fn warn(&self, message: impl AsRef<str>) {
        self.line("WARN", message);
    }

    fn error(&self, message: impl AsRef<str>) {
        self.line("ERROR", message);
    }
}

fn path_redaction_variants(value: &str) -> Vec<String> {
    let windows = value.replace('/', "\\");
    vec![
        windows.replace('\\', "\\\\"),
        windows,
        value.replace('\\', "/"),
    ]
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum LaunchCommand {
    All,
    Backend,
    Frontend,
    Infrastructure,
    Doctor,
    Status,
    Stop,
    Help,
    Version,
}

#[derive(Debug)]
struct Options {
    command: LaunchCommand,
    root: Option<PathBuf>,
    api_port: u16,
    web_port: u16,
    postgres_port: u16,
    redis_port: u16,
    open_browser: bool,
    install_dependencies: bool,
    start_infrastructure: bool,
    interactive: bool,
}

impl Default for Options {
    fn default() -> Self {
        Self {
            command: LaunchCommand::Help,
            root: None,
            api_port: DEFAULT_API_PORT,
            web_port: DEFAULT_WEB_PORT,
            postgres_port: DEFAULT_POSTGRES_PORT,
            redis_port: DEFAULT_REDIS_PORT,
            open_browser: true,
            install_dependencies: true,
            start_infrastructure: true,
            interactive: false,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct BackendPorts {
    postgres: u16,
    redis: u16,
}

impl BackendPorts {
    fn from_options(options: &Options) -> Self {
        Self {
            postgres: options.postgres_port,
            redis: options.redis_port,
        }
    }
}

struct ManagedProcesses {
    backend: Option<Child>,
    worker: Option<Child>,
    frontend: Option<Child>,
}

impl ManagedProcesses {
    fn new() -> Self {
        Self {
            backend: None,
            worker: None,
            frontend: None,
        }
    }

    fn has_children(&self) -> bool {
        self.backend.is_some() || self.worker.is_some() || self.frontend.is_some()
    }

    fn terminate(&mut self, logger: &Logger) {
        if let Some(child) = self.frontend.as_mut() {
            terminate_process_tree(child.id(), "frontend", logger);
            let _ = child.wait();
        }
        if let Some(child) = self.backend.as_mut() {
            terminate_process_tree(child.id(), "backend", logger);
            let _ = child.wait();
        }
        if let Some(child) = self.worker.as_mut() {
            terminate_process_tree(child.id(), "worker", logger);
            let _ = child.wait();
        }
        self.frontend = None;
        self.backend = None;
        self.worker = None;
    }
}

impl Drop for ManagedProcesses {
    fn drop(&mut self) {
        for child in [
            self.frontend.as_mut(),
            self.backend.as_mut(),
            self.worker.as_mut(),
        ]
        .into_iter()
        .flatten()
        {
            terminate_process_tree_quiet(child.id());
            let _ = child.wait();
        }
    }
}

fn main() {
    configure_console();
    let logger = match Logger::new() {
        Ok(logger) => logger,
        Err(error) => {
            eprintln!("ProofLayer Launcher: {error}");
            std::process::exit(1);
        }
    };

    print_banner();

    let options = match parse_options() {
        Ok(options) => options,
        Err(error) => {
            logger.error(error);
            print_help();
            pause_if_interactive(false);
            std::process::exit(2);
        }
    };

    if options.command == LaunchCommand::Help {
        print_help();
        pause_if_interactive(options.interactive);
        return;
    }
    if options.command == LaunchCommand::Version {
        println!("ProofLayer Launcher {VERSION}");
        return;
    }

    let root = match resolve_repository_root(options.root.as_deref()) {
        Ok(root) => root,
        Err(error) => {
            logger.error(error);
            pause_if_interactive(options.interactive);
            std::process::exit(2);
        }
    };
    if let Some(user_home) = env::var_os("USERPROFILE") {
        logger.add_redaction(user_home.to_string_lossy(), "<USER_HOME>");
    }
    logger.add_redaction(root.to_string_lossy(), "<REPOSITORY>");
    logger.info("Repository root verified.");
    logger.info(format!(
        "Log file: {}",
        logger
            .path
            .file_name()
            .and_then(|name| name.to_str())
            .unwrap_or("launcher.log")
    ));

    let result = execute(&options, &root, &logger);
    match result {
        Ok(()) => {
            if matches!(
                options.command,
                LaunchCommand::Doctor
                    | LaunchCommand::Status
                    | LaunchCommand::Stop
                    | LaunchCommand::Infrastructure
            ) {
                logger.ok("Command completed.");
            }
            pause_if_interactive(options.interactive);
        }
        Err(error) => {
            logger.error(error);
            logger.error(format!(
                "Detailed log: {}",
                logger
                    .path
                    .file_name()
                    .and_then(|name| name.to_str())
                    .unwrap_or("launcher.log")
            ));
            pause_if_interactive(options.interactive);
            std::process::exit(1);
        }
    }
}

fn execute(options: &Options, root: &Path, logger: &Logger) -> Result<(), String> {
    match options.command {
        LaunchCommand::All => launch_all(options, root, logger),
        LaunchCommand::Backend => launch_backend_only(options, root, logger),
        LaunchCommand::Frontend => launch_frontend_only(options, root, logger),
        LaunchCommand::Infrastructure => {
            ensure_docker(root, logger)?;
            start_infrastructure(options, root, logger).map(|_| ())
        }
        LaunchCommand::Doctor => doctor(root, logger),
        LaunchCommand::Status => status(root, options, logger),
        LaunchCommand::Stop => stop_everything(root, logger),
        LaunchCommand::Help | LaunchCommand::Version => Ok(()),
    }
}

fn parse_options() -> Result<Options, String> {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        let command = interactive_menu()?;
        return Ok(Options {
            command,
            interactive: true,
            ..Options::default()
        });
    }

    let mut options = Options::default();
    let mut command_seen = false;
    let mut index = 0;
    while index < args.len() {
        let argument = &args[index];
        match argument.as_str() {
            "all" | "start" => {
                options.command = LaunchCommand::All;
                command_seen = true;
            }
            "backend" | "api" => {
                options.command = LaunchCommand::Backend;
                command_seen = true;
            }
            "frontend" | "web" => {
                options.command = LaunchCommand::Frontend;
                command_seen = true;
            }
            "infra" | "infrastructure" => {
                options.command = LaunchCommand::Infrastructure;
                command_seen = true;
            }
            "doctor" => {
                options.command = LaunchCommand::Doctor;
                command_seen = true;
            }
            "status" => {
                options.command = LaunchCommand::Status;
                command_seen = true;
            }
            "stop" => {
                options.command = LaunchCommand::Stop;
                command_seen = true;
            }
            "help" | "-h" | "--help" | "/?" => {
                options.command = LaunchCommand::Help;
                command_seen = true;
            }
            "version" | "-V" | "--version" => {
                options.command = LaunchCommand::Version;
                command_seen = true;
            }
            "--no-open" => options.open_browser = false,
            "--skip-install" => options.install_dependencies = false,
            "--no-infra" => options.start_infrastructure = false,
            "--root" => {
                index += 1;
                let value = args
                    .get(index)
                    .ok_or_else(|| "--root requires a directory path".to_string())?;
                options.root = Some(PathBuf::from(value));
            }
            "--api-port" => {
                index += 1;
                options.api_port = parse_port(args.get(index), "--api-port")?;
            }
            "--web-port" => {
                index += 1;
                options.web_port = parse_port(args.get(index), "--web-port")?;
            }
            "--postgres-port" => {
                index += 1;
                options.postgres_port = parse_port(args.get(index), "--postgres-port")?;
            }
            "--redis-port" => {
                index += 1;
                options.redis_port = parse_port(args.get(index), "--redis-port")?;
            }
            _ if argument.starts_with("--root=") => {
                options.root = Some(PathBuf::from(argument.trim_start_matches("--root=")));
            }
            _ if argument.starts_with("--api-port=") => {
                options.api_port =
                    parse_port_value(argument.trim_start_matches("--api-port="), "--api-port")?;
            }
            _ if argument.starts_with("--web-port=") => {
                options.web_port =
                    parse_port_value(argument.trim_start_matches("--web-port="), "--web-port")?;
            }
            _ if argument.starts_with("--postgres-port=") => {
                options.postgres_port = parse_port_value(
                    argument.trim_start_matches("--postgres-port="),
                    "--postgres-port",
                )?;
            }
            _ if argument.starts_with("--redis-port=") => {
                options.redis_port =
                    parse_port_value(argument.trim_start_matches("--redis-port="), "--redis-port")?;
            }
            _ => return Err(format!("Unknown argument: {argument}")),
        }
        index += 1;
    }

    if !command_seen {
        return Err(
            "Choose a command: all, backend, frontend, infra, doctor, status, or stop".to_string(),
        );
    }
    Ok(options)
}

fn parse_port(value: Option<&String>, option: &str) -> Result<u16, String> {
    parse_port_value(
        value.ok_or_else(|| format!("{option} requires a port number"))?,
        option,
    )
}

fn parse_port_value(value: &str, option: &str) -> Result<u16, String> {
    let port = value
        .parse()
        .map_err(|_| format!("{option} requires a valid port from 1 to 65535"))?;
    if port == 0 {
        return Err(format!("{option} requires a valid port from 1 to 65535"));
    }
    Ok(port)
}

fn interactive_menu() -> Result<LaunchCommand, String> {
    println!("Choose what to run:\n");
    println!("  1  Frontend + backend");
    println!("  2  Backend API");
    println!("  3  Frontend web app");
    println!("  4  PostgreSQL + Redis only");
    println!("  5  System doctor");
    println!("  6  Status");
    println!("  7  Stop ProofLayer services");
    println!("  0  Exit\n");
    print!("Selection: ");
    io::stdout()
        .flush()
        .map_err(|error| format!("Could not write prompt: {error}"))?;
    let mut input = String::new();
    io::stdin()
        .read_line(&mut input)
        .map_err(|error| format!("Could not read selection: {error}"))?;
    match input.trim() {
        "1" => Ok(LaunchCommand::All),
        "2" => Ok(LaunchCommand::Backend),
        "3" => Ok(LaunchCommand::Frontend),
        "4" => Ok(LaunchCommand::Infrastructure),
        "5" => Ok(LaunchCommand::Doctor),
        "6" => Ok(LaunchCommand::Status),
        "7" => Ok(LaunchCommand::Stop),
        "0" | "" => Ok(LaunchCommand::Help),
        value => Err(format!("Unknown selection: {value}")),
    }
}

fn print_banner() {
    println!();
    println!("  ProofLayer Launcher {VERSION}");
    println!("  Reliable local frontend and backend orchestration");
    println!("  --------------------------------------------------");
    println!();
}

fn print_help() {
    println!("Usage:");
    println!("  ProofLayer.exe all [options]       Start infrastructure, API, and web app");
    println!("  ProofLayer.exe backend [options]   Start infrastructure and the API");
    println!("  ProofLayer.exe frontend [options]  Start the Next.js web app");
    println!("  ProofLayer.exe infra               Start PostgreSQL and Redis");
    println!("  ProofLayer.exe doctor              Check prerequisites");
    println!("  ProofLayer.exe status              Show local service status");
    println!("  ProofLayer.exe stop                Stop managed processes and Compose services");
    println!();
    println!("Options:");
    println!("  --root PATH       Explicit repository root");
    println!("  --api-port PORT   API port (default: 8000)");
    println!("  --web-port PORT   Web port (default: 3000)");
    println!("  --postgres-port PORT  PostgreSQL host port (default: 55432)");
    println!("  --redis-port PORT     Redis host port (default: 56379)");
    println!("  --no-open         Do not open the browser");
    println!("  --skip-install    Do not run npm ci when dependencies are missing or stale");
    println!("  --no-infra        Use externally managed PostgreSQL and Redis");
    println!();
    println!("Double-click ProofLayer.exe to open the interactive menu.");
}

fn pause_if_interactive(interactive: bool) {
    if !interactive {
        return;
    }
    println!("\nPress Enter to close...");
    let mut input = String::new();
    let _ = io::stdin().read_line(&mut input);
}

fn resolve_repository_root(explicit: Option<&Path>) -> Result<PathBuf, String> {
    if let Some(path) = explicit {
        let canonical = path
            .canonicalize()
            .map_err(|error| format!("Invalid repository root {}: {error}", path.display()))?;
        if is_repository_root(&canonical) {
            return Ok(friendly_windows_path(canonical));
        }
        return Err(format!(
            "{} is not a ProofLayer repository root",
            canonical.display()
        ));
    }

    let mut starts = Vec::new();
    if let Ok(current) = env::current_dir() {
        starts.push(current);
    }
    if let Ok(executable) = env::current_exe()
        && let Some(parent) = executable.parent()
    {
        starts.push(parent.to_path_buf());
    }

    for start in starts {
        for candidate in start.ancestors() {
            if is_repository_root(candidate) {
                return candidate
                    .canonicalize()
                    .map(friendly_windows_path)
                    .map_err(|error| {
                        format!("Could not resolve {}: {error}", candidate.display())
                    });
            }
        }
    }

    Err(
        "Could not locate the ProofLayer repository. Run the executable from the checkout or pass --root PATH."
            .to_string(),
    )
}

fn friendly_windows_path(path: PathBuf) -> PathBuf {
    let rendered = path.to_string_lossy();
    if let Some(unc) = rendered.strip_prefix(r"\\?\UNC\") {
        return PathBuf::from(format!(r"\\{unc}"));
    }
    if let Some(local) = rendered.strip_prefix(r"\\?\") {
        return PathBuf::from(local);
    }
    path
}

fn is_repository_root(path: &Path) -> bool {
    path.join("pyproject.toml").is_file()
        && path.join("docker-compose.yml").is_file()
        && path.join("apps").join("web").join("package.json").is_file()
        && path
            .join("packages")
            .join("core")
            .join("src")
            .join("prooflayer")
            .join("api")
            .join("main.py")
            .is_file()
}

fn launch_all(options: &Options, root: &Path, logger: &Logger) -> Result<(), String> {
    logger.info("Starting complete local development stack.");
    let mut processes = ManagedProcesses::new();

    let backend_ports = prepare_backend(options, root, logger)?;
    let backend_plan =
        backend_process_plan(http_success("127.0.0.1", options.api_port, "/health/live"));
    if backend_plan.start_worker {
        processes.worker = Some(spawn_worker(backend_ports, root, logger)?);
        ensure_process_started("worker", processes.worker.as_mut(), logger)?;
    }
    if backend_plan.start_api {
        processes.backend = Some(spawn_backend(options, backend_ports, root, logger)?);
        wait_for_http(
            "backend",
            "127.0.0.1",
            options.api_port,
            "/health/live",
            processes.backend.as_mut(),
            logger,
        )?;
    } else {
        logger.ok(format!(
            "Backend is already available at http://127.0.0.1:{}",
            options.api_port
        ));
    }

    prepare_frontend(options, root, logger)?;
    if !http_success("127.0.0.1", options.web_port, "/") {
        processes.frontend = Some(spawn_frontend(options, root, logger)?);
        wait_for_http(
            "frontend",
            "127.0.0.1",
            options.web_port,
            "/",
            processes.frontend.as_mut(),
            logger,
        )?;
    } else {
        logger.ok(format!(
            "Frontend is already available at http://127.0.0.1:{}",
            options.web_port
        ));
    }

    logger.ok(format!(
        "ProofLayer is ready: http://127.0.0.1:{}",
        options.web_port
    ));
    logger.info(format!(
        "API documentation: http://127.0.0.1:{}/docs",
        options.api_port
    ));
    if options.open_browser {
        open_browser(&format!("http://127.0.0.1:{}", options.web_port), logger);
    }
    supervise(&mut processes, options, logger)
}

fn launch_backend_only(options: &Options, root: &Path, logger: &Logger) -> Result<(), String> {
    let backend_ports = prepare_backend(options, root, logger)?;
    let backend_plan =
        backend_process_plan(http_success("127.0.0.1", options.api_port, "/health/live"));
    let mut processes = ManagedProcesses::new();
    if backend_plan.start_worker {
        processes.worker = Some(spawn_worker(backend_ports, root, logger)?);
        ensure_process_started("worker", processes.worker.as_mut(), logger)?;
    }
    if !backend_plan.start_api {
        logger.ok(format!(
            "Backend is already available at http://127.0.0.1:{}",
            options.api_port
        ));
        if options.open_browser {
            open_browser(
                &format!("http://127.0.0.1:{}/docs", options.api_port),
                logger,
            );
        }
    } else {
        processes.backend = Some(spawn_backend(options, backend_ports, root, logger)?);
        wait_for_http(
            "backend",
            "127.0.0.1",
            options.api_port,
            "/health/live",
            processes.backend.as_mut(),
            logger,
        )?;
        logger.ok(format!(
            "Backend is ready: http://127.0.0.1:{}",
            options.api_port
        ));
        if options.open_browser {
            open_browser(
                &format!("http://127.0.0.1:{}/docs", options.api_port),
                logger,
            );
        }
    }
    supervise(&mut processes, options, logger)
}

#[derive(Debug, PartialEq, Eq)]
struct BackendProcessPlan {
    start_worker: bool,
    start_api: bool,
}

fn backend_process_plan(api_available: bool) -> BackendProcessPlan {
    BackendProcessPlan {
        start_worker: true,
        start_api: !api_available,
    }
}

fn launch_frontend_only(options: &Options, root: &Path, logger: &Logger) -> Result<(), String> {
    prepare_frontend(options, root, logger)?;
    if !http_success("127.0.0.1", options.api_port, "/health/live") {
        logger.warn(format!(
            "Backend is not responding on port {}. The web app will start, but API requests will fail.",
            options.api_port
        ));
    }
    if http_success("127.0.0.1", options.web_port, "/") {
        logger.ok(format!(
            "Frontend is already available at http://127.0.0.1:{}",
            options.web_port
        ));
        if options.open_browser {
            open_browser(&format!("http://127.0.0.1:{}", options.web_port), logger);
        }
        return Ok(());
    }

    let mut processes = ManagedProcesses::new();
    processes.frontend = Some(spawn_frontend(options, root, logger)?);
    wait_for_http(
        "frontend",
        "127.0.0.1",
        options.web_port,
        "/",
        processes.frontend.as_mut(),
        logger,
    )?;
    logger.ok(format!(
        "Frontend is ready: http://127.0.0.1:{}",
        options.web_port
    ));
    if options.open_browser {
        open_browser(&format!("http://127.0.0.1:{}", options.web_port), logger);
    }
    supervise(&mut processes, options, logger)
}

fn prepare_backend(
    options: &Options,
    root: &Path,
    logger: &Logger,
) -> Result<BackendPorts, String> {
    require_python(logger)?;
    require_uv(logger)?;
    let ports = if options.start_infrastructure {
        ensure_docker(root, logger)?;
        start_infrastructure(options, root, logger)?
    } else {
        logger.warn("Skipping Docker infrastructure because --no-infra was supplied.");
        BackendPorts::from_options(options)
    };
    run_migrations(root, ports, logger)?;
    Ok(ports)
}

fn prepare_frontend(options: &Options, root: &Path, logger: &Logger) -> Result<(), String> {
    require_node(logger)?;
    let web = root.join("apps").join("web");
    if options.install_dependencies && node_dependencies_are_stale(&web) {
        logger.info("Installing exact frontend dependencies with npm ci.");
        run_checked("npm.cmd", &["ci"], &web, &[], logger)?;
        logger.ok("Frontend dependencies are ready.");
    } else if options.install_dependencies {
        logger.ok("Frontend dependencies match the lockfile.");
    } else {
        logger.warn("Skipping frontend dependency installation.");
    }
    Ok(())
}

fn require_python(logger: &Logger) -> Result<(), String> {
    let output = command_output("py", &["-3.14", "--version"], None, &[])?;
    if !output.contains("3.14.6") {
        return Err(format!(
            "Python 3.14.6 is required, but the launcher found: {}",
            output.trim()
        ));
    }
    logger.ok(format!(
        "Python {}",
        output.trim().trim_start_matches("Python ")
    ));
    Ok(())
}

fn require_uv(logger: &Logger) -> Result<(), String> {
    let output = command_output("py", &["-3.14", "-m", "uv", "--version"], None, &[])
        .map_err(|_| {
            "uv is not installed for Python 3.14. Install it with: py -3.14 -m pip install --user \"uv==0.12.0\""
                .to_string()
        })?;
    logger.ok(output.trim());
    Ok(())
}

fn require_node(logger: &Logger) -> Result<(), String> {
    let node = command_output("node", &["--version"], None, &[])
        .map_err(|_| "Node.js 24 or newer is required and was not found on PATH.".to_string())?;
    let major = node
        .trim()
        .trim_start_matches('v')
        .split('.')
        .next()
        .and_then(|value| value.parse::<u32>().ok())
        .unwrap_or(0);
    if major < 24 {
        return Err(format!(
            "Node.js 24 or newer is required, but {} is installed.",
            node.trim()
        ));
    }
    command_output("npm.cmd", &["--version"], None, &[])
        .map_err(|_| "npm was not found on PATH.".to_string())?;
    logger.ok(format!("Node.js {}", node.trim()));
    Ok(())
}

fn ensure_docker(root: &Path, logger: &Logger) -> Result<(), String> {
    command_output("docker", &["--version"], Some(root), &[])
        .map_err(|_| "Docker CLI was not found on PATH.".to_string())?;
    if docker_engine_ready(root) {
        logger.ok("Docker engine is ready.");
        return Ok(());
    }

    let candidates = [
        env::var_os("ProgramFiles").map(PathBuf::from).map(|path| {
            path.join("Docker")
                .join("Docker")
                .join("Docker Desktop.exe")
        }),
        env::var_os("LOCALAPPDATA")
            .map(PathBuf::from)
            .map(|path| path.join("Docker").join("Docker Desktop.exe")),
        env::var_os("LOCALAPPDATA").map(PathBuf::from).map(|path| {
            path.join("Programs")
                .join("DockerDesktop")
                .join("Docker Desktop.exe")
        }),
    ];
    if let Some(desktop) = candidates.into_iter().flatten().find(|path| path.is_file()) {
        logger.warn("Docker engine is not running. Starting Docker Desktop.");
        Command::new(&desktop)
            .spawn()
            .map_err(|error| format!("Could not start {}: {error}", desktop.display()))?;
        let deadline = Instant::now() + DOCKER_TIMEOUT;
        while Instant::now() < deadline {
            if SHUTDOWN_REQUESTED.load(Ordering::SeqCst) {
                return Err("Startup cancelled.".to_string());
            }
            if docker_engine_ready(root) {
                logger.ok("Docker Desktop is ready.");
                return Ok(());
            }
            thread::sleep(Duration::from_secs(2));
        }
        return Err("Docker Desktop did not become ready within 120 seconds.".to_string());
    }

    Err(
        "Docker engine is unavailable. Start Docker Desktop (or another Docker engine) before launching the backend. PostgreSQL and Redis are required."
            .to_string(),
    )
}

fn docker_engine_ready(root: &Path) -> bool {
    Command::new("docker")
        .args(["info", "--format", "{{.ServerVersion}}"])
        .current_dir(root)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .is_ok_and(|status| status.success())
}

fn start_infrastructure(
    options: &Options,
    root: &Path,
    logger: &Logger,
) -> Result<BackendPorts, String> {
    let ports = BackendPorts {
        postgres: select_host_port(
            root,
            "postgres",
            5432,
            options.postgres_port,
            "PostgreSQL",
            logger,
        )?,
        redis: select_host_port(root, "redis", 6379, options.redis_port, "Redis", logger)?,
    };
    let compose_environment = vec![
        (
            "PROOFLAYER_POSTGRES_PORT".to_string(),
            ports.postgres.to_string(),
        ),
        ("PROOFLAYER_REDIS_PORT".to_string(), ports.redis.to_string()),
    ];
    logger.info(format!(
        "Starting PostgreSQL on 127.0.0.1:{} and Redis on 127.0.0.1:{}.",
        ports.postgres, ports.redis
    ));
    run_checked(
        "docker",
        &[
            "compose",
            "up",
            "-d",
            "--wait",
            "--wait-timeout",
            "120",
            "postgres",
            "redis",
        ],
        root,
        &compose_environment,
        logger,
    )?;
    logger.ok("PostgreSQL and Redis are healthy.");
    Ok(ports)
}

fn select_host_port(
    root: &Path,
    service: &str,
    container_port: u16,
    preferred_port: u16,
    label: &str,
    logger: &Logger,
) -> Result<u16, String> {
    if let Some(port) = running_compose_port(root, service, container_port) {
        logger.ok(format!(
            "{label} already has a reachable Compose mapping on 127.0.0.1:{port}."
        ));
        return Ok(port);
    }
    if host_port_is_available(preferred_port) {
        return Ok(preferred_port);
    }
    let listener = TcpListener::bind(("127.0.0.1", 0))
        .map_err(|error| format!("Could not allocate a local port for {label}: {error}"))?;
    let selected = listener
        .local_addr()
        .map_err(|error| format!("Could not inspect the allocated {label} port: {error}"))?
        .port();
    drop(listener);
    logger.warn(format!(
        "{label} host port {preferred_port} is unavailable; using {selected} for this launch."
    ));
    Ok(selected)
}

fn running_compose_port(root: &Path, service: &str, container_port: u16) -> Option<u16> {
    let running = command_output(
        "docker",
        &["compose", "ps", "--status", "running", "--services"],
        Some(root),
        &[],
    )
    .ok()?;
    if !running.lines().any(|line| line.trim() == service) {
        return None;
    }
    let container_port = container_port.to_string();
    let mapping = command_output(
        "docker",
        &["compose", "port", service, &container_port],
        Some(root),
        &[],
    )
    .ok()?;
    let port = mapping
        .lines()
        .next()?
        .trim()
        .rsplit(':')
        .next()?
        .parse::<u16>()
        .ok()?;
    tcp_port_responds(port).then_some(port)
}

fn host_port_is_available(port: u16) -> bool {
    TcpListener::bind(("127.0.0.1", port)).is_ok()
}

fn tcp_port_responds(port: u16) -> bool {
    let address = SocketAddr::from(([127, 0, 0, 1], port));
    TcpStream::connect_timeout(&address, Duration::from_millis(400)).is_ok()
}

fn local_backend_environment(root: &Path, ports: BackendPorts) -> Vec<(String, String)> {
    vec![
        (
            "PROOFLAYER_DATABASE_URL".to_string(),
            format!(
                "postgresql+asyncpg://application_user:application_password@127.0.0.1:{}/prooflayer",
                ports.postgres
            ),
        ),
        (
            "PROOFLAYER_MIGRATION_DATABASE_URL".to_string(),
            format!(
                "postgresql+asyncpg://migration_owner:migration_password@127.0.0.1:{}/prooflayer",
                ports.postgres
            ),
        ),
        (
            "PROOFLAYER_REDIS_URL".to_string(),
            format!("redis://127.0.0.1:{}/0", ports.redis),
        ),
        (
            "PROOFLAYER_ALLOWED_REPOSITORY_ROOTS".to_string(),
            root.display().to_string(),
        ),
        ("PYTHONUTF8".to_string(), "1".to_string()),
    ]
}

fn run_migrations(root: &Path, ports: BackendPorts, logger: &Logger) -> Result<(), String> {
    logger.info("Applying database migrations.");
    let environment = local_backend_environment(root, ports);
    run_checked(
        "py",
        &[
            "-3.14", "-m", "uv", "run", "--frozen", "alembic", "upgrade", "head",
        ],
        root,
        &environment,
        logger,
    )?;
    logger.ok("Database migrations are current.");
    Ok(())
}

fn spawn_backend(
    options: &Options,
    backend_ports: BackendPorts,
    root: &Path,
    logger: &Logger,
) -> Result<Child, String> {
    logger.info(format!(
        "Starting FastAPI on http://127.0.0.1:{}",
        options.api_port
    ));
    let port = options.api_port.to_string();
    spawn_logged(
        "py",
        &[
            "-3.14",
            "-m",
            "uv",
            "run",
            "--frozen",
            "fastapi",
            "dev",
            "--entrypoint",
            "prooflayer.api.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            &port,
        ],
        root,
        &local_backend_environment(root, backend_ports),
        "API",
        logger,
    )
}

fn spawn_worker(
    backend_ports: BackendPorts,
    root: &Path,
    logger: &Logger,
) -> Result<Child, String> {
    logger.info("Starting the background indexing worker.");
    spawn_logged(
        "py",
        &[
            "-3.14",
            "-m",
            "uv",
            "run",
            "--frozen",
            "arq",
            "prooflayer.worker.WorkerSettings",
        ],
        root,
        &local_backend_environment(root, backend_ports),
        "WORK",
        logger,
    )
}

fn ensure_process_started(
    name: &str,
    process: Option<&mut Child>,
    logger: &Logger,
) -> Result<(), String> {
    let process = process.ok_or_else(|| format!("{name} process was not created"))?;
    thread::sleep(Duration::from_millis(750));
    if let Some(status) = process
        .try_wait()
        .map_err(|error| format!("Could not inspect {name} process: {error}"))?
    {
        return Err(format!("{name} exited during startup ({status})."));
    }
    logger.ok(format!("{name} process started."));
    Ok(())
}

fn spawn_frontend(options: &Options, root: &Path, logger: &Logger) -> Result<Child, String> {
    let web = root.join("apps").join("web");
    let port = options.web_port.to_string();
    let api_url = format!("http://127.0.0.1:{}", options.api_port);
    logger.info(format!(
        "Starting Next.js on http://127.0.0.1:{}",
        options.web_port
    ));
    spawn_logged(
        "npm.cmd",
        &[
            "run",
            "dev",
            "--",
            "--hostname",
            "127.0.0.1",
            "--port",
            &port,
        ],
        &web,
        &[("NEXT_PUBLIC_PROOFLAYER_API_URL".to_string(), api_url)],
        "WEB",
        logger,
    )
}

fn node_dependencies_are_stale(web: &Path) -> bool {
    let modules = web.join("node_modules");
    let lockfile = web.join("package-lock.json");
    let installed_lockfile = modules.join(".package-lock.json");
    if !modules.is_dir() || !installed_lockfile.is_file() {
        return true;
    }
    let source_modified = lockfile.metadata().and_then(|value| value.modified());
    let installed_modified = installed_lockfile
        .metadata()
        .and_then(|value| value.modified());
    match (source_modified, installed_modified) {
        (Ok(source), Ok(installed)) => source > installed,
        _ => true,
    }
}

fn wait_for_http(
    name: &str,
    host: &str,
    port: u16,
    path: &str,
    mut child: Option<&mut Child>,
    logger: &Logger,
) -> Result<(), String> {
    logger.info(format!("Waiting for {name} readiness."));
    let deadline = Instant::now() + READY_TIMEOUT;
    let mut last_report = Instant::now();
    while Instant::now() < deadline {
        if SHUTDOWN_REQUESTED.load(Ordering::SeqCst) {
            return Err("Startup cancelled.".to_string());
        }
        if http_success(host, port, path) {
            logger.ok(format!("{name} health check passed."));
            return Ok(());
        }
        if let Some(process) = child.as_deref_mut()
            && let Some(status) = process
                .try_wait()
                .map_err(|error| format!("Could not inspect {name} process: {error}"))?
        {
            return Err(format!("{name} exited before becoming ready ({status})."));
        }
        if last_report.elapsed() >= Duration::from_secs(10) {
            logger.info(format!("Still waiting for {name}..."));
            last_report = Instant::now();
        }
        thread::sleep(Duration::from_millis(500));
    }
    Err(format!(
        "{name} did not become healthy at http://{host}:{port}{path} within {} seconds.",
        READY_TIMEOUT.as_secs()
    ))
}

fn http_success(host: &str, port: u16, path: &str) -> bool {
    let address = format!("{host}:{port}");
    let socket: SocketAddr = match address.parse() {
        Ok(socket) => socket,
        Err(_) => return false,
    };
    let mut stream = match TcpStream::connect_timeout(&socket, Duration::from_millis(350)) {
        Ok(stream) => stream,
        Err(_) => return false,
    };
    let _ = stream.set_read_timeout(Some(Duration::from_millis(700)));
    let _ = stream.set_write_timeout(Some(Duration::from_millis(700)));
    let request = format!(
        "GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\nUser-Agent: ProofLayer-Launcher/{VERSION}\r\n\r\n"
    );
    if stream.write_all(request.as_bytes()).is_err() {
        return false;
    }
    let mut response = [0_u8; 256];
    let read = match stream.read(&mut response) {
        Ok(read) => read,
        Err(_) => return false,
    };
    let head = String::from_utf8_lossy(&response[..read]);
    let status = head
        .lines()
        .next()
        .and_then(|line| line.split_whitespace().nth(1))
        .and_then(|value| value.parse::<u16>().ok());
    status.is_some_and(|code| (200..400).contains(&code))
}

fn supervise(
    processes: &mut ManagedProcesses,
    options: &Options,
    logger: &Logger,
) -> Result<(), String> {
    if !processes.has_children() {
        return Ok(());
    }
    remove_stop_signal();
    write_state(processes, options, logger)?;
    logger.info("Press Ctrl+C to stop frontend/backend processes.");
    let result = loop {
        if SHUTDOWN_REQUESTED.load(Ordering::SeqCst) {
            logger.info("Shutdown requested.");
            break Ok(());
        }
        if external_stop_requested() {
            logger.info("Stop requested by another launcher process.");
            break Ok(());
        }
        if let Some(child) = processes.backend.as_mut()
            && let Some(status) = child
                .try_wait()
                .map_err(|error| format!("Could not inspect backend process: {error}"))?
        {
            if external_stop_requested() {
                break Ok(());
            }
            break process_exit_result("backend", status);
        }
        if let Some(child) = processes.frontend.as_mut()
            && let Some(status) = child
                .try_wait()
                .map_err(|error| format!("Could not inspect frontend process: {error}"))?
        {
            if external_stop_requested() {
                break Ok(());
            }
            break process_exit_result("frontend", status);
        }
        if let Some(child) = processes.worker.as_mut()
            && let Some(status) = child
                .try_wait()
                .map_err(|error| format!("Could not inspect worker process: {error}"))?
        {
            if external_stop_requested() {
                break Ok(());
            }
            break process_exit_result("worker", status);
        }
        thread::sleep(Duration::from_millis(250));
    };
    processes.terminate(logger);
    remove_state();
    remove_stop_signal();
    logger.info(
        "Frontend, backend, and worker processes stopped. Docker infrastructure remains available.",
    );
    result
}

fn process_exit_result(name: &str, status: ExitStatus) -> Result<(), String> {
    if status.success() {
        Ok(())
    } else {
        Err(format!("{name} process exited unexpectedly ({status})."))
    }
}

fn spawn_logged(
    program: &str,
    args: &[&str],
    cwd: &Path,
    environment: &[(String, String)],
    prefix: &str,
    logger: &Logger,
) -> Result<Child, String> {
    let mut command = Command::new(program);
    command
        .args(args)
        .current_dir(cwd)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    for (key, value) in environment {
        command.env(key, value);
    }
    let mut child = command.spawn().map_err(|error| {
        format!(
            "Could not start {} in {}: {error}",
            display_command(program, args),
            cwd.display()
        )
    })?;
    if let Some(stdout) = child.stdout.take() {
        pump_output(stdout, prefix.to_string(), logger.clone());
    }
    if let Some(stderr) = child.stderr.take() {
        pump_output(stderr, prefix.to_string(), logger.clone());
    }
    Ok(child)
}

fn pump_output<R: Read + Send + 'static>(reader: R, prefix: String, logger: Logger) {
    thread::spawn(move || {
        for line in BufReader::new(reader).lines() {
            match line {
                Ok(line) => logger.line(&prefix, line),
                Err(error) => {
                    logger.warn(format!("Could not read {prefix} output: {error}"));
                    break;
                }
            }
        }
    });
}

fn run_checked(
    program: &str,
    args: &[&str],
    cwd: &Path,
    environment: &[(String, String)],
    logger: &Logger,
) -> Result<(), String> {
    logger.info(format!("Running: {}", display_command(program, args)));
    let mut command = Command::new(program);
    command
        .args(args)
        .current_dir(cwd)
        .stdin(Stdio::inherit())
        .stdout(Stdio::inherit())
        .stderr(Stdio::inherit());
    for (key, value) in environment {
        command.env(key, value);
    }
    let status = command.status().map_err(|error| {
        format!(
            "Could not run {} in {}: {error}",
            display_command(program, args),
            cwd.display()
        )
    })?;
    if status.success() {
        Ok(())
    } else {
        Err(format!(
            "{} failed with {status}",
            display_command(program, args)
        ))
    }
}

fn command_output(
    program: &str,
    args: &[&str],
    cwd: Option<&Path>,
    environment: &[(String, String)],
) -> Result<String, String> {
    let mut command = Command::new(program);
    command
        .args(args)
        .stdin(Stdio::null())
        .stderr(Stdio::piped())
        .stdout(Stdio::piped());
    if let Some(cwd) = cwd {
        command.current_dir(cwd);
    }
    for (key, value) in environment {
        command.env(key, value);
    }
    let output = command
        .output()
        .map_err(|error| format!("Could not run {}: {error}", display_command(program, args)))?;
    let stdout = String::from_utf8_lossy(&output.stdout);
    let stderr = String::from_utf8_lossy(&output.stderr);
    let combined = format!("{stdout}{stderr}");
    if output.status.success() {
        Ok(combined)
    } else {
        Err(format!(
            "{} failed: {}",
            display_command(program, args),
            combined.trim()
        ))
    }
}

fn display_command(program: &str, args: &[&str]) -> String {
    let safe_args = args
        .iter()
        .map(|arg| {
            if arg.contains(' ') {
                format!("\"{arg}\"")
            } else {
                (*arg).to_string()
            }
        })
        .collect::<Vec<_>>()
        .join(" ");
    format!("{program} {safe_args}")
}

#[cfg(windows)]
fn terminate_process_tree(pid: u32, name: &str, logger: &Logger) {
    logger.info(format!("Stopping {name} process tree (PID {pid})."));
    terminate_process_tree_quiet(pid);
}

#[cfg(windows)]
fn terminate_process_tree_quiet(pid: u32) {
    let _ = Command::new("taskkill.exe")
        .args(["/PID", &pid.to_string(), "/T", "/F"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
}

#[cfg(not(windows))]
fn terminate_process_tree(pid: u32, name: &str, logger: &Logger) {
    logger.info(format!("Stopping {name} process (PID {pid})."));
    terminate_process_tree_quiet(pid);
}

#[cfg(not(windows))]
fn terminate_process_tree_quiet(pid: u32) {
    let _ = Command::new("kill").arg(pid.to_string()).status();
}

fn state_path() -> PathBuf {
    env::var_os("LOCALAPPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(env::temp_dir)
        .join("ProofLayer")
        .join("launcher.state")
}

fn stop_signal_path() -> PathBuf {
    env::var_os("LOCALAPPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(env::temp_dir)
        .join("ProofLayer")
        .join("launcher.stop")
}

fn external_stop_requested() -> bool {
    stop_signal_path().is_file()
}

fn remove_stop_signal() {
    let _ = fs::remove_file(stop_signal_path());
}

fn write_state(
    processes: &ManagedProcesses,
    options: &Options,
    logger: &Logger,
) -> Result<(), String> {
    let path = state_path();
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
    }
    let mut lines = Vec::new();
    if let Some(child) = processes.backend.as_ref() {
        lines.push(format!("backend={}", child.id()));
    }
    if let Some(child) = processes.worker.as_ref() {
        lines.push(format!("worker={}", child.id()));
    }
    if let Some(child) = processes.frontend.as_ref() {
        lines.push(format!("frontend={}", child.id()));
    }
    lines.push(format!("api_port={}", options.api_port));
    lines.push(format!("web_port={}", options.web_port));
    fs::write(&path, lines.join("\n"))
        .map_err(|error| format!("Could not write {}: {error}", path.display()))?;
    logger.info("Managed process state recorded.");
    Ok(())
}

fn read_state() -> Vec<(String, u32)> {
    let Ok(content) = fs::read_to_string(state_path()) else {
        return Vec::new();
    };
    content
        .lines()
        .filter_map(|line| {
            let (name, value) = line.split_once('=')?;
            if !matches!(name, "backend" | "worker" | "frontend") {
                return None;
            }
            value.parse::<u32>().ok().map(|pid| (name.to_string(), pid))
        })
        .collect()
}

fn read_state_ports() -> (Option<u16>, Option<u16>) {
    let Ok(content) = fs::read_to_string(state_path()) else {
        return (None, None);
    };
    let mut api_port = None;
    let mut web_port = None;
    for line in content.lines() {
        let Some((name, value)) = line.split_once('=') else {
            continue;
        };
        match name {
            "api_port" => api_port = value.parse().ok(),
            "web_port" => web_port = value.parse().ok(),
            _ => {}
        }
    }
    (api_port, web_port)
}

fn remove_state() {
    let _ = fs::remove_file(state_path());
}

fn stop_everything(root: &Path, logger: &Logger) -> Result<(), String> {
    let stop_signal = stop_signal_path();
    if let Some(parent) = stop_signal.parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
    }
    fs::write(&stop_signal, b"stop")
        .map_err(|error| format!("Could not write {}: {error}", stop_signal.display()))?;
    for (name, pid) in read_state() {
        terminate_process_tree(pid, &name, logger);
    }
    remove_state();

    if docker_engine_ready(root) {
        logger.info("Stopping ProofLayer Docker Compose services.");
        run_checked("docker", &["compose", "stop"], root, &[], logger)?;
    } else {
        logger.warn("Docker engine is not running; no Compose services were stopped.");
    }
    Ok(())
}

fn doctor(root: &Path, logger: &Logger) -> Result<(), String> {
    logger.info("Running prerequisite diagnostics.");
    let mut failures = Vec::new();

    record_check(
        "Repository layout",
        Ok("valid".to_string()),
        logger,
        &mut failures,
    );
    record_check(
        "Python 3.14.6",
        command_output("py", &["-3.14", "--version"], None, &[]),
        logger,
        &mut failures,
    );
    record_check(
        "uv",
        command_output("py", &["-3.14", "-m", "uv", "--version"], None, &[]),
        logger,
        &mut failures,
    );
    record_check(
        "Node.js",
        command_output("node", &["--version"], None, &[]),
        logger,
        &mut failures,
    );
    record_check(
        "npm",
        command_output("npm.cmd", &["--version"], None, &[]),
        logger,
        &mut failures,
    );
    record_check(
        "Docker CLI",
        command_output("docker", &["--version"], Some(root), &[]),
        logger,
        &mut failures,
    );
    if docker_engine_ready(root) {
        logger.ok("Docker engine: ready");
    } else {
        logger.warn("Docker engine: unavailable (required for the backend)");
        failures.push("Docker engine".to_string());
    }

    let api = if http_success("127.0.0.1", DEFAULT_API_PORT, "/health/live") {
        "responding"
    } else {
        "not running"
    };
    let web = if http_success("127.0.0.1", DEFAULT_WEB_PORT, "/") {
        "responding"
    } else {
        "not running"
    };
    logger.info(format!("API port {DEFAULT_API_PORT}: {api}"));
    logger.info(format!("Web port {DEFAULT_WEB_PORT}: {web}"));

    if failures.is_empty() {
        logger.ok("All required development prerequisites are ready.");
        Ok(())
    } else {
        Err(format!(
            "Doctor found missing or unavailable prerequisites: {}",
            failures.join(", ")
        ))
    }
}

fn record_check(
    name: &str,
    result: Result<String, String>,
    logger: &Logger,
    failures: &mut Vec<String>,
) {
    match result {
        Ok(value) => logger.ok(format!("{name}: {}", value.trim())),
        Err(error) => {
            logger.warn(format!("{name}: {error}"));
            failures.push(name.to_string());
        }
    }
}

fn status(root: &Path, options: &Options, logger: &Logger) -> Result<(), String> {
    logger.info("Checking ProofLayer service status.");
    let (state_api_port, state_web_port) = read_state_ports();
    let api_port = state_api_port.unwrap_or(options.api_port);
    let web_port = state_web_port.unwrap_or(options.web_port);
    if http_success("127.0.0.1", api_port, "/health/live") {
        logger.ok(format!("Backend: http://127.0.0.1:{} (healthy)", api_port));
    } else {
        logger.warn(format!(
            "Backend: http://127.0.0.1:{} (not responding)",
            api_port
        ));
    }
    if http_success("127.0.0.1", web_port, "/") {
        logger.ok(format!(
            "Frontend: http://127.0.0.1:{} (responding)",
            web_port
        ));
    } else {
        logger.warn(format!(
            "Frontend: http://127.0.0.1:{} (not responding)",
            web_port
        ));
    }
    if docker_engine_ready(root) {
        logger.ok("Docker engine: ready");
        let services = command_output(
            "docker",
            &["compose", "ps", "--status", "running", "--services"],
            Some(root),
            &[],
        )
        .unwrap_or_default();
        if services.trim().is_empty() {
            logger.info("Compose services: none running");
        } else {
            logger.info(format!(
                "Compose services: {}",
                services.split_whitespace().collect::<Vec<_>>().join(", ")
            ));
        }
    } else {
        logger.warn("Docker engine: unavailable");
    }
    Ok(())
}

fn open_browser(url: &str, logger: &Logger) {
    match Command::new("explorer.exe")
        .arg(url)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
    {
        Ok(_) => logger.info(format!("Opened {url}")),
        Err(error) => logger.warn(format!("Could not open browser: {error}")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn port_parser_accepts_valid_ports() {
        assert_eq!(parse_port_value("3000", "--web-port"), Ok(3000));
        assert_eq!(parse_port_value("65535", "--web-port"), Ok(65535));
    }

    #[test]
    fn port_parser_rejects_zero_and_invalid_values() {
        assert!(parse_port_value("0", "--api-port").is_err());
        assert!(parse_port_value("not-a-port", "--api-port").is_err());
        assert!(parse_port_value("65536", "--api-port").is_err());
    }

    #[test]
    fn command_display_quotes_arguments_with_spaces() {
        assert_eq!(
            display_command("tool", &["plain", "two words"]),
            "tool plain \"two words\""
        );
    }

    #[test]
    fn windows_verbatim_prefix_is_hidden_from_users() {
        assert_eq!(
            friendly_windows_path(PathBuf::from(r"\\?\C:\work\project")),
            PathBuf::from(r"C:\work\project")
        );
        assert_eq!(
            friendly_windows_path(PathBuf::from(r"\\?\UNC\server\share\repo")),
            PathBuf::from(r"\\server\share\repo")
        );
    }

    #[test]
    fn redaction_variants_cover_python_escaped_windows_paths() {
        let variants = path_redaction_variants(r"C:\work\project");
        assert!(variants.contains(&r"C:\work\project".to_string()));
        assert!(variants.contains(&r"C:\\work\\project".to_string()));
        assert!(variants.contains(&"C:/work/project".to_string()));
    }

    #[test]
    fn existing_api_still_gets_a_supervised_worker() {
        assert_eq!(
            backend_process_plan(true),
            BackendProcessPlan {
                start_worker: true,
                start_api: false,
            }
        );
        assert_eq!(
            backend_process_plan(false),
            BackendProcessPlan {
                start_worker: true,
                start_api: true,
            }
        );
    }
}
