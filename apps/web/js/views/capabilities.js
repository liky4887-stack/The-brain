import { el, clear } from "../dom.js";
import { table } from "./common.js";

export function renderCapabilities(root, ctx) {
  const caps = ctx.store.get().capabilities; clear(root);
  root.append(el("h2", {}, "What this tool can and cannot do"),
    el("p", {}, "Read from the server (GET /api/capabilities). A feature is enabled only if its backend function exists and is tested."),
    table(["Feature", "Status", "Backend", "Endpoint", "Note"], caps.map((c) => [c.label, c.status, c.backend || "–", c.endpoint || "–", c.note || ""]), "Capabilities", true));
}
