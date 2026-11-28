import { lstat, readdir } from "node:fs/promises";
import { isAbsolute, join, normalize } from "node:path";
import { Collection, loadConfig, getType } from "@callumalpass/mdbase";
import { buildCalendarEntries } from "@tasknotes/model/calendar";
import { DEFAULT_FIELD_MAPPING, getFrontmatterTags, mapTaskFromFrontmatter } from "@tasknotes/model/mapping";
import { getRecurrenceDisplayText } from "@tasknotes/model/recurrence";
import type { CalendarTask } from "@tasknotes/model/calendar";
import { loadRawTaskType, findTaskNotesImplementation, loadFieldMapping, normalizeFrontmatter, loadArchiveTag } from "./field-mapping.js";

const VERSION = "mdbase-tasknotes-0.2.0-rc.3/tasknotes-model-0.3.0-rc.21";
const selectedTask = ["id", "path", "title", "status", "archived", "scheduled", "due", "timeEstimate", "dateModified", "recurrence", "recurrence_anchor", "recurrence_original_date", "complete_instances", "skipped_instances", "recurrence_parent", "occurrence_date", "occurrence_materialization", "occurrence_next_trigger", "occurrence_template", "occurrence_past_horizon", "occurrence_future_horizon"];
const selectedEntry = ["id", "taskId", "type", "start", "end", "allDay", "isCompleted", "isSkipped", "recurringKind", "instanceDate", "recurringTemplateTime", "isMaterializedOccurrence", "occurrenceParent"];
const selectedBlock = ["id", "title", "startTime", "endTime", "attachments"];
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
function pick(v: object, keys: readonly string[]): Record<string, unknown> {
  const fields = v as Record<string, unknown>;
  return Object.fromEntries(keys.filter(k => fields[k] !== undefined).map(k => [k, fields[k]]));
}
function relativePath(p: string): boolean {
  return !!p && !isAbsolute(p) && !p.includes("\\") && normalize(p) === p && !p.split("/").some(x => x === ".." || x === ".") && p.endsWith(".md");
}
async function rejectJournals(root: string): Promise<void> {
  for (const name of ["type-pack-transactions", "batch-transactions"]) {
    const path = join(root, ".mdbase", name);
    try {
      const stat = await lstat(path);
      if (!stat.isDirectory() || (await readdir(path)).length) throw new Error("pending_journal");
    } catch (e: unknown) {
      if (!record(e) || e.code !== "ENOENT") throw e;
    }
  }
}
async function main(): Promise<void> {
  const out: {source_version: string; complete: boolean; warnings: string[]; tasks: Record<string, unknown>[]; entries: Record<string, unknown>[]; timeblocks: Record<string, unknown>[]} = { source_version: VERSION, complete: true, warnings: [], tasks: [], entries: [], timeblocks: [] };
  const fail = (code: string) => { out.complete = false; if (!out.warnings.includes(code)) out.warnings.push(code); };
  try {
    const [root, asOf, timezone, boundText, ...daily] = process.argv.slice(2);
    const bound = Number(boundText);
    if (!root || !asOf || !timezone || !/^\d+$/.test(boundText || "") || !Number.isSafeInteger(bound) || bound < 1 || bound > 100000 || !/^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/.test(asOf) || !Number.isFinite(Date.parse(asOf))) throw new Error("invalid_arguments");
    new Intl.DateTimeFormat("en", { timeZone: timezone }).format();
    const paths = daily.map(value => {
      const eq = value.indexOf("=");
      const day = value.slice(0, eq), path = value.slice(eq + 1);
      if (eq < 0 || !/^\d{4}-\d\d-\d\d$/.test(day) || !relativePath(path)) throw new Error("invalid_daily_path");
      return { day, path };
    });
    if (paths.length > bound || new Set(paths.map(p => p.day)).size !== paths.length || new Set(paths.map(p => p.path)).size !== paths.length) throw new Error("invalid_daily_path");
    await rejectJournals(root);
    const config = await loadConfig(root);
    if (!config.valid || !config.config) throw new Error("invalid_collection");
    const type = await getType(root, config.config, "task");
    if (!type.valid || !type.type) throw new Error("missing_task_type");
    const rawType = await loadRawTaskType(root);
    const implementation = findTaskNotesImplementation(rawType);
    if (!implementation || implementation.version !== "0.3.0-rc.6" || !record(implementation.fields)) throw new Error("unsupported_task_type");
    const binding = record(implementation.binding) ? implementation.binding : {};
    const statusBinding = record(binding.status) ? binding.status : {};
    if (!Array.isArray(statusBinding.completed_values) || !statusBinding.completed_values.every((v: unknown) => typeof v === "string")) throw new Error("unsupported_task_type");
    const completedStatuses: string[] = statusBinding.completed_values;
    if (statusBinding.skipped_values !== undefined && (!Array.isArray(statusBinding.skipped_values) || !statusBinding.skipped_values.every((v: unknown) => typeof v === "string"))) throw new Error("unsupported_task_type");
    const skippedStatuses: string[] = Array.isArray(statusBinding.skipped_values) ? statusBinding.skipped_values : [];
    const mapping = await loadFieldMapping(root);
    const archiveTag = await loadArchiveTag(root);
    const opened = await Collection.open(root, { skipTypePackRecovery: true });
    if (!opened.collection || opened.error) throw new Error("collection_open_failed");
    const collection = opened.collection;
    const query = await collection.v03Operations().query({ types: ["task"], limit: bound + 1, include_body: false, frontmatter_mode: "both" });
    if (!query.valid || query.diagnostics?.length || !record(query.result) || !Array.isArray(query.result.results) || !record(query.result.meta) || typeof query.result.meta.has_more !== "boolean") throw new Error("query_failed");
    const rows = query.result.results;
    if (query.result.meta.has_more || rows.length > bound) fail("task_limit");
    const tasks: CalendarTask[] = [];
    for (const row of rows.slice(0, bound)) {
      if (!record(row) || typeof row.path !== "string" || !relativePath(row.path) || !record(row.frontmatter) || !record(row.effective_frontmatter)) { fail("invalid_task"); continue; }
      const fm = normalizeFrontmatter(row.frontmatter, mapping);
      const effective = normalizeFrontmatter(row.effective_frontmatter, mapping);
      // The spec mapper emits camel-case roles; the model mapper expects its
      // default physical keys (including snake-case occurrence fields).
      const modelFm: Record<string, unknown> = { id: fm.id, tags: fm.tags };
      for (const [role, field] of Object.entries(DEFAULT_FIELD_MAPPING)) if (fm[role] !== undefined) modelFm[field] = fm[role];
      const mapped = mapTaskFromFrontmatter(DEFAULT_FIELD_MAPPING, modelFm, row.path);
      const tags = getFrontmatterTags(fm.tags);
      const status = mapped.status || (typeof effective.status === "string" ? effective.status : "");
      if (!status) fail("invalid_task");
      const task: CalendarTask = { ...mapped, path: row.path, title: mapped.title || row.path, status, archived: tags.some(v => v === archiveTag.replace(/^#/, "")) };
      // Never let mapper coercion or silent recurrence failures erase malformed evidence.
      for (const role of ["scheduled", "due", "dateModified", "recurrence"]) if (fm[role] != null && (typeof fm[role] !== "string" || !fm[role])) fail("invalid_task");
      if (fm.timeEstimate != null && (typeof fm.timeEstimate !== "number" || !Number.isFinite(fm.timeEstimate))) fail("invalid_task");
      for (const role of ["completeInstances", "skippedInstances"]) if (fm[role] != null && (!Array.isArray(fm[role]) || !fm[role].every((v: unknown) => typeof v === "string" && /^\d{4}-\d\d-\d\d$/.test(v)))) fail("invalid_task");
      if (task.recurrence && getRecurrenceDisplayText(task.recurrence) === "rrule") fail("invalid_recurrence");
      // Raw scheduling metadata is authority; model conversion is only for expansion.
      const exposed = pick(task, selectedTask);
      for (const role of ["scheduled", "due", "dateModified"]) if (typeof fm[role] === "string") exposed[role] = fm[role];
      if (typeof fm.timeEstimate === "number" && Number.isFinite(fm.timeEstimate)) exposed.timeEstimate = fm.timeEstimate;
      out.tasks.push(exposed);
      tasks.push(task);
    }
    const now = Date.parse(asOf);
    const range = { start: new Date(now - 8 * 86400000).toISOString(), end: new Date(now + 2 * 86400000).toISOString() };
    const entries = buildCalendarEntries({ tasks, range, now: asOf, timezone, settings: { showScheduled: true, showRecurring: true, showDue: false, showScheduledToDueSpan: false, showTimeEntries: false, showOverdueOnToday: false, showCompletedRecurringInstances: true, showSkippedRecurringInstances: true, completedStatuses: [...completedStatuses, ...skippedStatuses] } });
    if (entries.length > bound) fail("entry_limit");
    out.entries = entries.slice(0, bound).map(entry => {
      const result = pick(entry, selectedEntry);
      const task = tasks.find(t => (t.id || t.path) === entry.taskId);
      if (task && skippedStatuses.includes(task.status || "")) result.isSkipped = true;
      return result;
    });
    for (const { day, path } of paths) {
      try {
        await lstat(join(root, path));
      } catch (error: unknown) {
        if (record(error) && error.code === "ENOENT") continue;
        fail("daily_read_failed"); continue;
      }
      const result = await collection.read(path);
      if (result.error) { fail("daily_read_failed"); continue; }
      if (result.valid === false || result.warnings?.length || !record(result.frontmatter)) { fail("daily_read_failed"); continue; }
      const blocks = result.rawFrontmatter?.timeblocks ?? result.frontmatter.timeblocks;
      if (blocks === undefined) continue;
      if (!Array.isArray(blocks)) { fail("invalid_timeblocks"); continue; }
      for (const block of blocks) {
        if (out.timeblocks.length >= bound) { fail("timeblock_limit"); break; }
        if (!record(block) || typeof block.id !== "string" || typeof block.title !== "string" || typeof block.startTime !== "string" || typeof block.endTime !== "string" || (block.attachments !== undefined && (!Array.isArray(block.attachments) || !block.attachments.every((x: unknown) => typeof x === "string")))) { fail("invalid_timeblock"); continue; }
        out.timeblocks.push({ ...pick(block, selectedBlock), day, path });
      }
    }
  } catch (error: unknown) {
    const allowed = ["invalid_arguments", "invalid_daily_path", "pending_journal", "invalid_collection", "missing_task_type", "unsupported_task_type", "collection_open_failed", "query_failed"];
    const message = error instanceof Error ? error.message : "";
    if (message === "Unable to read a collection record") fail("collection_record_unreadable");
    else if (record(error) && typeof error.code === "string" && ["EACCES", "ENOENT", "ENOTDIR", "ELOOP", "EROFS", "EIO"].includes(error.code)) fail("collection_io_" + error.code.toLowerCase());
    else fail(allowed.includes(message) ? message : "collector_error");
  }
  process.stdout.write(JSON.stringify(out) + "\n");
}
void main();
