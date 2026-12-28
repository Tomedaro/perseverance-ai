import { lstat, readdir, readFile } from "node:fs/promises";
import { isAbsolute, join, normalize } from "node:path";
import { Collection, loadConfig, getType } from "@callumalpass/mdbase";
import { buildCalendarEntries } from "@tasknotes/model/calendar";
import { detectTaskFile, normalizeExcludedFolders } from "@tasknotes/model/config";
import { DEFAULT_FIELD_MAPPING, getFrontmatterTags, mapTaskFromFrontmatter } from "@tasknotes/model/mapping";
import { getRecurrenceDisplayText } from "@tasknotes/model/recurrence";
import type { CalendarTask } from "@tasknotes/model/calendar";
import { loadRawTaskType, findTaskNotesImplementation, loadFieldMapping, normalizeFrontmatter, loadArchiveTag } from "./field-mapping.js";

const VERSION = "mdbase-tasknotes-0.2.0-rc.3/tasknotes-model-0.3.0-rc.21";
// tasknotes.task contracts this reader was checked against. rc.7 (TaskNotes 5.2) adds only date-times
// without a zone, which every consumer already reads in the local zone.
const CONTRACTS = ["0.3.0-rc.6", "0.3.0-rc.7"];
const selectedTask = ["id", "path", "title", "status", "archived", "scheduled", "due", "timeEstimate", "dateModified", "recurrence", "complete_instances"];
const selectedEntry = ["id", "taskId", "type", "start", "end", "allDay", "isCompleted", "isSkipped", "instanceDate"];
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
async function readSettings(root: string): Promise<Record<string, unknown>> {
  const path = join(root, ".obsidian", "plugins", "tasknotes", "data.json");
  const info = await lstat(path);
  if (!info.isFile() || info.size > 4 * 1024 * 1024) throw new Error("invalid_plugin_settings");
  const value: unknown = JSON.parse(await readFile(path, "utf8"));
  if (!record(value)) throw new Error("invalid_plugin_settings");
  return value;
}
function within(path: string, folder: string): boolean {
  return !!folder && (path === folder || path.startsWith(folder + "/"));
}
// A note whose frontmatter cannot be parsed may only be ignored when its raw
// bytes cannot plausibly carry the task marker: no tag/type token in the
// header, no YAML escape/alias/tag syntax that could encode one, and no
// hashtag anywhere in the file (code blocks included, deliberately conservative).
async function provablyUnrelated(root: string, path: string, tag: string): Promise<boolean> {
  const full = join(root, path);
  const info = await lstat(full);
  if (!info.isFile() || info.size > 2 * 1024 * 1024) return false;
  const text = (await readFile(full, "utf8")).toLowerCase();
  if (text.includes("#" + tag)) return false;
  const lines = text.split(/\r?\n/);
  let end = lines.length;
  if (lines[0]?.trim() === "---") {
    for (let i = 1; i < lines.length; i++) if (lines[i].trim() === "---" || lines[i].trim() === "...") { end = i; break; }
  }
  const header = lines.slice(0, end).join("\n");
  if (header.includes(tag) || header.includes("task") || header.includes("\\")) return false;
  return !/(?:^|[\s\[{,:-])[&*!][^\s]/m.test(header);
}
async function main(): Promise<void> {
  const out: {source_version: string; complete: boolean; warnings: string[]; odd: string[]; tasks: Record<string, unknown>[]; entries: Record<string, unknown>[]; timeblocks: Record<string, unknown>[]} = { source_version: VERSION, complete: true, warnings: [], odd: [], tasks: [], entries: [], timeblocks: [] };
  // `path`: the note to look at, so that the user can be told where the trouble is.
  const fail = (code: string, path?: string) => {
    out.complete = false;
    if (!out.warnings.includes(code)) out.warnings.push(code);
    if (path && !out.odd.includes(path)) out.odd.push(path);
  };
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
    if (!implementation || !CONTRACTS.includes(String(implementation.version)) || !record(implementation.fields)) throw new Error("unsupported_task_type");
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
    const settings = await readSettings(root);
    const method = settings.taskIdentificationMethod ?? "tag";
    if (method !== "tag" && method !== "property") throw new Error("unsupported_task_detection");
    const tag = typeof settings.taskTag === "string" && settings.taskTag.trim() ? settings.taskTag.trim().replace(/^#/, "").toLowerCase() : "task";
    const primary = typeof settings.tasksFolder === "string" ? settings.tasksFolder.replace(/^\/+|\/+$/g, "") : "";
    const excluded = normalizeExcludedFolders(settings.excludedFolders);
    const detection = { method, tag, propertyName: settings.taskPropertyName, propertyValue: settings.taskPropertyValue, excludedFolders: settings.excludedFolders } as Parameters<typeof detectTaskFile>[0]["taskDetection"];
    const defaultStatus = typeof settings.defaultTaskStatus === "string" ? settings.defaultTaskStatus : "";
    const dailyPaths = new Set(paths.map(p => p.path));
    // Scan every record so tagged tasks outside the default folder are found;
    // the read-only patch makes directory/scan failures throw rather than vanish.
    const files = await collection.scanFiles();
    if (files.length > 200000) throw new Error("collection_too_large");
    const rows: Record<string, unknown>[] = [];
    let skipped = 0;
    for (const path of files) {
      if (!path.endsWith(".md") || excluded.some(folder => within(path, folder))) continue;
      const result = await collection.read(path);
      if (result.error) {
        const unrelated = result.error.code === "invalid_frontmatter" && method === "tag" && !within(path, primary) && !dailyPaths.has(path) && await provablyUnrelated(root, path, tag);
        if (unrelated) skipped++;
        else fail(within(path, primary) || dailyPaths.has(path) || result.error.code === "invalid_frontmatter" ? "possible_task_unreadable" : "collection_record_unreadable", path);
        continue;
      }
      if (!record(result.frontmatter)) { fail("collection_record_unreadable", path); continue; }
      const raw = record(result.rawFrontmatter) ? result.rawFrontmatter : result.frontmatter;
      const body = typeof result.body === "string" ? result.body : "";
      const isTask = (result.types ?? []).includes("task") || detectTaskFile({ taskDetection: detection, frontmatter: raw, body, filePath: path });
      if (!isTask) continue;
      if (rows.length >= bound) { fail("task_limit"); break; }
      rows.push({ path, frontmatter: raw, effective_frontmatter: result.frontmatter });
    }
    if (skipped > 0) out.warnings.push("unrelated_malformed_notes_skipped");
    const tasks: CalendarTask[] = [];
    for (const row of rows) {
      if (!record(row) || typeof row.path !== "string" || !relativePath(row.path) || !record(row.frontmatter) || !record(row.effective_frontmatter)) { fail("invalid_task", String(row.path)); continue; }
      const fm = normalizeFrontmatter(row.frontmatter, mapping);
      const effective = normalizeFrontmatter(row.effective_frontmatter, mapping);
      // The spec mapper emits camel-case roles; the model mapper expects its
      // default physical keys (including snake-case occurrence fields).
      const modelFm: Record<string, unknown> = { id: fm.id, tags: fm.tags };
      for (const [role, field] of Object.entries(DEFAULT_FIELD_MAPPING)) if (fm[role] !== undefined) modelFm[field] = fm[role];
      const mapped = mapTaskFromFrontmatter(DEFAULT_FIELD_MAPPING, modelFm, row.path);
      const tags = getFrontmatterTags(fm.tags);
      const status = mapped.status || (typeof effective.status === "string" ? effective.status : "") || defaultStatus;
      if (!status) fail("invalid_task", row.path);
      const task: CalendarTask = { ...mapped, path: row.path, title: mapped.title || row.path, status, archived: tags.some(v => v === archiveTag.replace(/^#/, "")) };
      // Never let mapper coercion or silent recurrence failures erase malformed evidence.
      for (const role of ["scheduled", "due", "dateModified", "recurrence"]) if (fm[role] != null && (typeof fm[role] !== "string" || !fm[role])) fail("invalid_task", row.path);
      if (fm.timeEstimate != null && (typeof fm.timeEstimate !== "number" || !Number.isFinite(fm.timeEstimate))) fail("invalid_task", row.path);
      for (const role of ["completeInstances", "skippedInstances"]) if (fm[role] != null && (!Array.isArray(fm[role]) || !fm[role].every((v: unknown) => typeof v === "string" && /^\d{4}-\d\d-\d\d$/.test(v)))) fail("invalid_task", row.path);
      if (task.recurrence && getRecurrenceDisplayText(task.recurrence) === "rrule") fail("invalid_recurrence", row.path);
      // Raw scheduling metadata is authority; model conversion is only for expansion.
      const exposed = pick(task, selectedTask);
      for (const role of ["scheduled", "due", "dateModified"]) if (typeof fm[role] === "string") exposed[role] = fm[role];
      if (typeof fm.timeEstimate === "number" && Number.isFinite(fm.timeEstimate)) exposed.timeEstimate = fm.timeEstimate;
      // Project names only, for matching user-approved Start kits (change 0013). Non-text values are
      // dropped rather than failing the read: projects never affect scheduling or intent.
      const projectList = Array.isArray(fm.projects) ? fm.projects : fm.projects == null ? [] : [fm.projects];
      const projects = projectList.filter((v: unknown): v is string => typeof v === "string")
        .map(v => { const link = v.trim().match(/^\[\[([^\]|]+)(?:\|([^\]]+))?\]\]$/); return link ? (link[2] ?? link[1].split("/").pop()!.replace(/\.md$/, "")) : v; })
        .map(v => v.trim()).filter(v => v.length > 0 && v.length <= 120 && !/[\u0000-\u001f\u007f]/.test(v)).slice(0, 10);
      if (projects.length) exposed.projects = projects;
      // Completion facts for the home panel (change 0014): booleans from the configured completed and
      // skipped statuses, and plain dates. Malformed dates are dropped rather than failing the read:
      // they never affect scheduling or intent.
      exposed.completed = completedStatuses.includes(status);
      exposed.skipped = skippedStatuses.includes(status);
      for (const role of ["completedDate", "dateCreated"]) {
        const day = typeof fm[role] === "string" ? fm[role].trim().slice(0, 10) : "";
        const parsed = /^\d{4}-\d\d-\d\d$/.test(day) ? new Date(day + "T00:00:00Z") : null;
        if (parsed && !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === day) exposed[role] = day;
      }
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
        fail("daily_read_failed", path); continue;
      }
      const result = await collection.read(path);
      if (result.error) { fail("daily_read_failed", path); continue; }
      if (result.valid === false || result.warnings?.length || !record(result.frontmatter)) { fail("daily_read_failed", path); continue; }
      const blocks = result.rawFrontmatter?.timeblocks ?? result.frontmatter.timeblocks;
      if (blocks === undefined) continue;
      if (!Array.isArray(blocks)) { fail("invalid_timeblocks", path); continue; }
      for (const block of blocks) {
        if (out.timeblocks.length >= bound) { fail("timeblock_limit"); break; }
        if (!record(block) || typeof block.id !== "string" || typeof block.title !== "string" || typeof block.startTime !== "string" || typeof block.endTime !== "string" || (block.attachments !== undefined && (!Array.isArray(block.attachments) || !block.attachments.every((x: unknown) => typeof x === "string")))) { fail("invalid_timeblock", path); continue; }
        out.timeblocks.push({ ...pick(block, selectedBlock), day, path });
      }
    }
  } catch (error: unknown) {
    const allowed = ["invalid_arguments", "invalid_daily_path", "pending_journal", "invalid_collection", "missing_task_type", "unsupported_task_type", "unsupported_task_detection", "collection_open_failed", "collection_too_large", "invalid_plugin_settings"];
    const message = error instanceof Error ? error.message : "";
    if (message === "Unable to read a collection record") fail("collection_record_unreadable");
    else if (record(error) && typeof error.code === "string" && ["EACCES", "ENOENT", "ENOTDIR", "ELOOP", "EROFS", "EIO"].includes(error.code)) fail("collection_io_" + error.code.toLowerCase());
    else fail(allowed.includes(message) ? message : "collector_error");
  }
  process.stdout.write(JSON.stringify(out) + "\n");
}
void main();
