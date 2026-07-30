import { requireRole, type User } from "./auth.js";

export type Report = {
  id: string;
  status: "ready";
};

export function getReport(user: User, reportId: string): Report {
  requireRole(user, "analyst");
  return { id: reportId, status: "ready" };
}
