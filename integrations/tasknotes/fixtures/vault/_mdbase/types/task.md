---
kind: mdbase.type
name: task
version: 5
match:
  where:
    tags:
      contains: task
schema:
  dialect: json-schema-2020-12
  value:
    type: object
    additionalProperties: true
    properties:
      id: {type: string}
      title: {type: string}
      status: {type: string}
      dateCreated: {type: string}
      planned: {type: string}
      due: {type: string}
      estimate: {type: number}
      modified: {type: string}
      recurrence: {type: string}
      complete_instances: {type: array}
      skipped_instances: {type: array}
      tags: {type: array}
collection:
  display:
    name_field: title
implements:
  - contract: tasknotes.task
    version: 0.3.0-rc.6
    fields:
      id: id
      title: title
      status: status
      dateCreated: dateCreated
      scheduled: planned
      due: due
      timeEstimate: estimate
      dateModified: modified
      recurrence: recurrence
      completeInstances: complete_instances
      skippedInstances: skipped_instances
      tags: tags
    binding:
      profiles: [core-lite, recurrence, materialized-occurrences]
      capabilities: [archive]
      title:
        storage: frontmatter
      status:
        values: [open, done]
        default: open
        completed_values: [done]
        skipped_values: []
        definitions:
          - {value: open, label: Open, color: "#808080", is_completed: false, is_skipped: false, order: 0}
          - {value: done, label: Done, color: "#00aa00", is_completed: true, is_skipped: false, order: 1}
      priority:
        values: [normal]
        default: normal
        definitions:
          - {value: normal, label: Normal, color: "#808080", weight: 0}
      recurrence:
        syntax: tasknotes
        maintain_due_date_offset: false
      occurrences:
        identity_roles: [recurrenceParent, occurrenceDate]
        default_materialization: manual
        default_next_trigger: completion
      links:
        accepted_formats: [wikilink, markdown]
      archive:
        archived_tag: archived
---
