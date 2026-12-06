# Organigram rules

The organigram looks like an organizational chart: the upper components tell the lower ones what to do. It shows the hierarchy of control and the dependencies. Every rule has an ID, the rule and why.

### ORG-01 Subject
The diagram shows who directs whom. An upper box gives orders to the boxes below it; the lower ones act on them, answer requests and report errors back. Talk goes both ways, but the hierarchy runs one way.

**Why:** Thinking of the firmware as an org chart shows where control flows and where a part answers to more than one boss.

### ORG-02 Main at the top
`main` is the single box at the top. Below it come the product features and the algorithm's parts, the most complex ones highest; below them the parts they use, down to the drivers and the communication boxes at the bottom.

**Why:** The whole system is one hierarchy; filling it from the top keeps each part under the part that needs it.

### ORG-03 The same boxes as the block diagram
Boxes are the code boxes of the software block diagram (`draft/software-block-diagram.md`), with the same names; device boxes and aspects are not drawn. A block that contains blocks there is a box that contains its parts here, styled `owner` (`owner_driver` when it is a driver). Things that every task does, such as feeding the watchdog or logging, are not boxes and get no arrows. A part found here that the block diagram lacks is added there too: tell the developer, and update it with the software block diagram skill.

**Why:** Two views of the same parts show problems neither shows alone; different names would hide them.

### ORG-04 Arrows point down
An arrow goes from the box that directs to the box it directs or uses. No arrow points up: a lower box that must tell an upper one something answers or reports through what the upper box offers. An arrow can start or end on a part inside an owner box, to show which part directs or is used. An arrow to the owner box means the owner as a whole.

**Why:** The hierarchy is the control structure; an upward arrow is a dependency that couples the lower part to the upper one.

### ORG-05 Shared parts are marked
A box directed by more than one box gets the `shared` class. Each part inside an owner box is judged on its own, by the arrows that end on it. For each one, the developer says how contention is avoided (one owner, a lock, a flag), or the conflict is a design question.

**Why:** A part with two bosses gets conflicting orders; sharing is often needed, but it is a red flag that makes the system less robust.

### ORG-06 Only what the brief and the drafts say
The boxes come from the software block diagram; the order of control from the brief's scenarios. A fact the diagram needs but the brief lacks becomes an open question.

**Why:** The brief is the ground truth; a diagram that adds facts would split it into two.

### ORG-07 Style by class
Boxes are styled only through the classes in this skill's `classes.yaml`: `main`, `driver`, `bus`, `shared`, `owner`, `owner_driver`; other boxes have none. A new kind of box gets a new class there, never an inline style.

**Why:** The same class gives the same look in the hand-drawn and the generated diagram, so the two can be compared.
