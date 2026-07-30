export interface User {
  id: string;
  roles: string[];
}

export function requireRole(user: User, role: string): void {
  if (!user.roles.includes(role)) {
    throw new Error(`role required: ${role}`);
  }
}
