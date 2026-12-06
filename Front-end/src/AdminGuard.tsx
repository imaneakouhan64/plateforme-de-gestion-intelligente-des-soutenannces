import { Outlet, Navigate } from "react-router-dom";

const STAFF_ROLES = ["admin", "chef", "teacher"];

export default function AdminGuard() {
  const token = localStorage.getItem("token");
  const role = localStorage.getItem("role");

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  if (!role || !STAFF_ROLES.includes(role)) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
