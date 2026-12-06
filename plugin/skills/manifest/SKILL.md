---
name: manifest
description: Write an ESP-IDF project's manifest (the folder .esp-architecture/manifest/) from its hand-drawn diagrams in .esp-architecture/draft/, generate the diagrams from it and compare them with the drafts until they match. Use when the developer has drawn the diagrams and wants the architecture as code, or asks to update the manifest after a draft changed.
---

# Manifest

Turns the hand-drawn diagrams into architecture as code. The drafts in `.esp-architecture/draft/` are the target; the manifest is right when the diagrams generated from it match them.

## Boundaries

- **Read only the brief and the drafts** (`.esp-architecture/brief/`, `.esp-architecture/draft/`), never the project's code. A fact the manifest needs but neither holds becomes an open question in `brief/open-questions.md` (`- Asked by: manifest`, `- Blocks: ...`).
- **Write** the manifest folder `.esp-architecture/manifest/`, `.esp-architecture/design-decisions/` and the generated `.esp-architecture/diagrams/`. Never a draft: a draft that must change goes back to its diagram skill, which runs in this session before the manifest goes on.
- What the project builds (system, context, hardware, interfaces) stays in `brief/world.yaml`; the manifest holds only the design and refers to the brief's ids.

## From the drafts to the manifest

| Draft | Manifest |
|---|---|
| Software block diagram: a block in the processor | an entry in `subsystems.yaml`, with `class` (its class in the draft). Its label is its `id` with spaces |
| a shared block (SWB-15) | a subsystem with its `shared_N` class and its `badge` letter; each user component `uses` a header of it, though the draft has no line |
| a block's inner blocks | its components, each a file `components/<id>.yaml` with `subsystem`; a block drawn as one box is a subsystem with one component |
| a block inside a block that holds its own parts | a subsystem with `parent`, the outer block's id |
| lines in a box, under a separator | the component's `lines` |
| a device's aspect group | an entry in `aspects.yaml`: `device`, `bus`, `names`, and `title` when more than one |
| a line from a communication box to a block | the block's component `hardware` lists that bus (or the device) |
| a line between two blocks | a `uses` between components of the two |
| Organigram: an arrow | the box that directs `uses` a header of the box it points to: that header is in the target component's `interfaces`. The top box is the component `main`, which the software block diagram leaves out with any block that holds only it |
| an arrow to or from an owner box | an arrow lands on a component, because a header belongs to one, and starts at a component: an owner box gets arrows from its components, each with its own `uses`. When a draft points at or from a whole owner box, send it back to the organigram skill to draw the arrows between components |
| an arrow to a communication box | the component's `hardware` lists that bus |
| Layering diagram: a layer | a layer in `layers.yaml`, ordered from the top; its label is its `id` with spaces; each component's `layer` |
| a block drawn as one box | its subsystem's `layer`; the box is labeled with the subsystem's `id`, and its components' lines go to it (`main` is never drawn) |
| Tasks and interrupts named in the drafts | `tasks`, `isrs` in `concurrency.yaml` |

An ID is the name in snake_case, the same name everywhere (RULE-025): a draft box labeled "modem controller" is the component `modem_controller`. There is no `name` field.

Files, each with `version: 1`: `layers.yaml` (`layers`, and `allow_sideways`), `subsystems.yaml`, `aspects.yaml` and `concurrency.yaml` (both optional), and one `components/<id>.yaml` per component, named by its `id`.

A component declares its public headers in `interfaces` as `{header, includes}`: a header is named `<id>.h` or `<id>_<role>.h` and is unique in the project, and `includes` names other headers of the same component that it extends or joins. A component lists in `uses` every header of another component that it includes. A declared header that nothing uses fails the validator (RULE-021), so declare a header only when a draft's line needs it.

Every component gets a `path`, its own ESP-IDF component directory: `main` for the component `main`, `components/<id>` for every other one. The architecture comes before the code, so the directory need not exist yet: `check_architecture.py` reports a component without code as missing, which does not fail. Add `sources` only when the developer decides that two components share a directory, and `idf_requires` for the ESP-IDF or managed components (for example `esp_driver_uart`, `espressif/mqtt`) a component can use. Without `idf_requires`, the checker fails on every such `REQUIRES` once the code exists.

Every subsystem, layer and component cites the design decisions behind it (`decisions: [DEC-nnn]`), each a record in `design-decisions/DEC-nnn-slug.md` that cites the requirements it serves. Write a record for each real choice the drafts made; ask the developer for the alternatives when the drafts do not show them.

## Steps

1. Read the brief and every draft.
2. Write or update the manifest by the table above, and the design decision records.
3. Check it:

   ```
   python <plugin>/tools/validate_manifest.py .esp-architecture/manifest
   python <plugin>/tools/check_records.py --project .
   python <plugin>/tools/generate_diagrams.py --project .
   python <plugin>/tools/compare_diagrams.py --project .
   ```

4. Read each difference `compare_diagrams.py` reports and fix it in the manifest. When the manifest cannot express what a draft shows, the gap is in the generator or the schema: tell the developer and open an issue in the plugin's repository rather than bending the manifest.
5. Repeat until every diagram matches. When the developer approves and asks to commit (for example "Approved, commit"), commit the manifest, the records and the generated diagrams; without that, leave them uncommitted. The project's CI can then keep them in step with `generate_diagrams.py --check`.

The comparison is by graph: boxes by their labels and nesting, lines with their kind and label, and classes. Ids, layout, empty pad boxes, invisible links and the order of lines do not count. A draft's `<br/>` line breaks inside a title or a line's label are spaces, so wrapping does not count; the two parts of a two-way label, split by `<hr>`, are compared in order.
