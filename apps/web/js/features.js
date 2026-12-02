// Every user-visible action is declared here and bound to a backend capability id
// (GET /api/capabilities). A control may be enabled only if the server reports that
// capability as "available". Anything else renders disabled with the server's note.
export const CONTROLS = [
  { id: "load-demo", capability: "data.demo", label: "Load synthetic demo" },
  { id: "import-csv", capability: "data.csv", label: "Import CSV files" },
  { id: "import-json", capability: "data.json", label: "Import JSON tables" },
  { id: "run-plan", capability: "plan.solve", label: "Make plan" },
  { id: "run-replan", capability: "replan.run", label: "Replan from actuals" },
  { id: "export-lines", capability: "export.csv", label: "Download plan lines (CSV)" },
  { id: "csv-schema", capability: "data.csv-schema", label: "CSV file schema" },
  { id: "timeline", capability: "plan.timeline", label: "Gantt timeline" },
  { id: "export-xlsx", capability: "export.xlsx", label: "Download plan (Excel)" },
  { id: "downtime", capability: "replan.downtime", label: "Line downtime" },
  { id: "rest-connector", capability: "connector.rest", label: "REST connector" },
  { id: "erp-connector", capability: "connector.erp", label: "Odoo / SAP / MES" },
];
export function controlState(control, capabilities) {
  const cap = capabilities.find((c) => c.id === control.capability);
  if (!cap) return { enabled: false, reason: "Not reported by the server: treated as unavailable." };
  if (cap.status === "available") return { enabled: true, reason: "" };
  const lead = "Needs setup/account, not tested live";
  const note = cap.note || "";
  const prefix = cap.status === "disabled" ? (note.startsWith(lead) ? "" : lead + ". ") : "Not supported. ";
  return { enabled: false, reason: prefix + note };
}
