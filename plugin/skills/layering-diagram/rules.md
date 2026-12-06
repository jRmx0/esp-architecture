# Layering diagram rules

The layering diagram looks for the layers in the firmware: it is built from the bottom up, each box touching what it uses. It shows which parts belong together and which are too entangled. Every rule has an ID, the rule and why.

### LAY-01 Subject
The diagram shows the layers of the firmware and what each box uses directly below it. Its purpose is to find boxes that should be merged, grouped behind one interface, or split.

**Why:** Layers show where an interface can hide a group of parts, and where a shared part makes the design harder than it looks.

### LAY-02 Build from the bottom
The bottom layer holds the boxes that go off the processor: the communication boxes. Each layer above holds the boxes that use the layer below, up to the product functions at the top. Layers are rows, one subgraph each, named and ordered from the top.

**Why:** Starting from the hardware puts every box above the parts it depends on, so the layers emerge instead of being imposed.

### LAY-03 Touching is using
A box is joined by a line to every box it uses in the layer below; boxes that several others use are joined to all of them. Lines have no arrows: the layers give the direction. A line never skips up.

**Why:** In a drawing, touching shows use; a box used by many touches many, which is where the complexity is.

### LAY-04 Size shows sharing
A box used by more than one box gets the `large` class, even when its code seems simple; every other box stays the same size. Size follows from the lines, never from a guess at how hard a box is to build.

**Why:** Shared resources add complexity; marking them makes the cost visible before it is paid.

### LAY-05 Read the diagram for changes
After drawing, point out to the developer: boxes that touch only each other (candidates to merge), boxes side by side with the same lines above and below (candidates to merge), groups always used together (candidates for one interface), and a lower box many boxes try to touch (a candidate to split). The developer decides; a change also goes to the other drafts.

**Why:** The diagram's value is in the design changes it suggests; a simpler drawing means a simpler design.

### LAY-06 The same boxes as the other drafts
Boxes are the code boxes of the software block diagram, and the lines follow the organigram's arrows, with the same names. `main` is not drawn, as in the software block diagram. A block that holds parts may be drawn as one box in one layer, with its name, when the boxes around it use it as a whole: the lines of its parts go to that box, and lines between its parts are not drawn. Draw the parts when boxes use different parts of it.

**Why:** Different views of the same parts show problems neither shows alone; different names would hide them.

### LAY-07 Only what the brief and the drafts say
A fact the diagram needs but the brief lacks becomes an open question.

**Why:** The brief is the ground truth; a diagram that adds facts would split it into two.

### LAY-08 Style by class
Boxes and layers are styled only through the classes in this skill's `classes.yaml`: `layer` for a layer's subgraph, `bus`, `large`; other boxes have none. A new kind of box gets a new class there, never an inline style.

**Why:** The same class gives the same look in the hand-drawn and the generated diagram, so the two can be compared.
