import assert from "node:assert/strict";
import test from "node:test";

import { requireRole } from "./auth.ts";

test("requireRole rejects a user without the requested role", () => {
  assert.throws(
    () => requireRole({ id: "user-1", roles: ["viewer"] }, "analyst"),
    /role required: analyst/,
  );
});
