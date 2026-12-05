# Context diagram rules

The context diagram is a you-are-here map: how the device fits into the world at large. Every rule has an ID, the rule and why.

### CTX-01 Subject
The diagram shows how the device is used: the device, the people who use it, the servers and other devices it deals with, and the other parties of its use cases. It answers what problem the device solves and what goes in and out of it.

**Why:** It keeps the device's goals in view while the design goes deeper, and it helps find the requirements and the likely changes.

### CTX-02 One box for the device
The device is one box, drawn with the `subject` class and the system's name. Nothing inside it is shown.

**Why:** The diagram is about relationships, not contents; what is inside belongs to the block diagrams.

### CTX-03 One box per party
Each actor of `brief/world.yaml` is one box with its name only: a person, a system (a server, a service) or a device, each with the class named after its kind. No descriptions in boxes.

**Why:** Names are enough to read relationships; descriptions stay in the brief, where they can change without redrawing.

### CTX-04 Lines are flows
A line joins two parties that exchange something, the device or two actors. It points the way the flow goes, and carries a short label of what flows. A flow between two actors is drawn when the device's use depends on it.

Flows both ways between two parties share one double-headed line, `a <-- "..." --> b`. Its label has two parts, separated by `<hr>`: first the `↓` part, the flow from the upper box to the lower one, then the `↑` part. In a left-to-right diagram the parts are `→` (from the left box) and then `←`. Inside a part, a long list wraps with `<br>`:

```
autopilot <-- "↓ modem bytes, pin commands,<br>flow control, link version<hr>↑ modem bytes, modem status,<br>flow control, link version,<br>counters, logs" --> gw
```

**Why:** Inputs and outputs, to the users and to the system at large, are what the diagram is for; one line per pair keeps it readable, and the separated parts, the downward one first, read in the same order as the diagram.

### CTX-05 Only what the brief says
Every box and line comes from the brief: `context` in `world.yaml`, checked against the scenarios in `brief.md`. A party or flow the scenarios need but the brief lacks becomes an open question, never an invented box.

**Why:** The brief is the ground truth; a diagram that adds facts would split it into two.

### CTX-06 Top down
The device sits in the middle; the parties that start the scenarios sit above it, the ones the device serves or depends on below it.

**Why:** A reader follows a use case from top to bottom without crossing lines.

### CTX-07 Style by class
Boxes are styled only through the classes in this skill's `classes.yaml`. A new kind of box gets a new class there, never an inline style.

**Why:** The same class gives the same look in the hand-drawn and the generated diagram, so the two can be compared.
