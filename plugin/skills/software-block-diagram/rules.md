# Software block diagram rules

The software block diagram shows the firmware's pieces, from the hardware to the product function. It starts from the hardware block diagram and diverges from it as blocks are added. Every rule has an ID, the rule and why.

### SWB-01 Subject
The diagram shows every piece from the hardware up to the product function: communication boxes, drivers, and the blocks above them (stores, buffers, command handlers, state machines, algorithms). It has no `main`, and it does not show who controls whom. Better too many boxes at first than too few: they can be merged later.

**Why:** It is where the objects of the design are found; control is the organigram's job.

### SWB-02 Outside boxes
One box per device the processor talks to directly, over wires or over its own radio. A device reached through another device is not drawn: a server behind a modem belongs to the context diagram.

**Why:** Each directly attached device needs code that talks to it; what lies beyond is another device's business.

### SWB-03 Communication boxes
Inside the processor, one box per communication resource (a bus, a set of GPIO pins, the radio), labelled with its peripheral or pins. A bus shared by several devices may be drawn once per device, so its lines stay short.

**Why:** The communication method is separate from the device on it; each is code to write.

### SWB-04 One owner per shared bus
Each shared bus has exactly one driver, and all its communication boxes connect to it. No other box touches the bus.

**Why:** One owner controls access, so contention is handled in one place.

### SWB-05 Lines
A line means that two boxes belong next to each other, because one uses the other directly. It has no arrow and no label, and does not tell data from control. A shared block (SWB-15) has no lines: badges stand for them.

**Why:** In a drawn diagram lines replace position; direction and who calls whom are the organigram's job.

### SWB-06 Aspects
An aspect is one thing about an outside device that the firmware stores, exchanges, switches or senses. Every connection (one bus, however many wires, or one GPIO pin) has at least one aspect of its own. Stored: one aspect per region with its own purpose. Exchanged: one per bus, both directions together. Switched or sensed: one per pin.

**Why:** Naming what the firmware does with each connection shows what each driver must offer, without the device's own internals.

### SWB-07 Aspect groups
Inside a device box, the aspects that use the same communication box sit in one inner box. With more than one aspect, the inner box gets a title and a separator line, and the aspects are lines under it; GPIO aspects in pin order.

**Why:** The group shows which aspects travel over which connection.

### SWB-08 Aspect names
An aspect is a lowercase noun of one or two words, not the bus, pin, protocol or device name.

**Why:** The name says what the firmware deals with, which outlives the hardware that carries it.

### SWB-09 Drivers
Each device has one driver, the box next to its communication boxes. It translates between what travels over the connection and what the rest of the firmware asks for. A device with several connections may have one driver per connection when those connections have different users (a modem's data link used by a bridge, its pins by a controller); each is then named after the device and its connection (`modem data driver`). One driver may serve several devices with one purpose (a modem driver that also switches the modem's status light). It is named `<device> driver` after the device's role, never its part number (RULE-013), or `<aspect> driver` when the device only passes bytes on (a USB bridge: console driver); a driver of several devices is named after the main one. The processor may have a driver of its own for its chip-specific code (restart, watchdog, boot counter, load): `<processor> driver`, with no communication box.

**Why:** Drivers hold the device's details, so the blocks above them get a narrow interface; the processor's own features are details of the same kind. A driver per connection, when the connections have different users, keeps a change for one user inside one driver.

### SWB-10 Own code
Inside the processor, every box except the communication boxes is code of this project. Ready-made code is drawn only when it is a device's driver and no driver of this project wraps it; it is then a system driver. The framework's log and flashing are not drawn.

**Why:** The diagram shows what the project must write and own.

### SWB-11 Blocks own what they write
A block inside a block belongs to the block that creates and writes it. Other blocks read it, or change it only in the ways the owner offers (like an RTOS event group: the owner creates it, others set their bits), through the outer block's lines; lines from outside go to the outer block. A block's contents may instead be lines in its box, under a title and a separator, when they are data or actions rather than blocks of their own.

**Why:** One writer per piece of state keeps ownership clear and the interfaces narrow.

### SWB-12 Classes
Communication boxes are `bus`, drivers `driver`, system drivers `system_driver`, outer blocks that own inner blocks `owner` (a driver that owns inner blocks: `owner_driver`), device boxes and their aspects `device`, empty layout cells `pad`. Other blocks have no class. Shared blocks are `shared_1`, `shared_2`, ... (SWB-15). Boxes are styled only through this skill's `classes.yaml`; a new kind of box gets a new class there, never an inline style. The only inline styles are the two parts of SWB-15 that a class cannot reach: the badge `<span style='color:...'>` in the color of its shared class, and the `<div style='text-align:center'>` around a container title that has a badge line.

**Why:** The same class gives the same look in the hand-drawn and the generated diagram, so the two can be compared.

### SWB-13 Layout
Blocks inside a block sit in a grid of two rows; an odd count leaves one empty `pad` cell.

**Why:** A grid keeps the outer block compact, so the diagram stays readable at its full size.

### SWB-14 Only what the brief says
Devices and connections come from `hardware` and the radio links in `brief/world.yaml`; product functions from the brief's requirements and scenarios. A fact the diagram needs but the brief lacks becomes an open question. How the blocks are cut is design: agree it with the developer. The drawing holds the choice.

**Why:** The brief is the ground truth; a diagram that adds facts would split it into two.

### SWB-15 Shared blocks
A shared block is a block that nearly every other block uses, such as counters, a log or a task check. It is drawn with no lines to its users. It gets the next free shared class (`shared_1`, `shared_2`, ...), which gives it its own color and a dotted border, and a badge: one circled capital letter in that color, from a word of its name (Ⓒ counters, Ⓛ log, Ⓦ for a task check that feeds the watchdog). The badge stands before the shared block's name: `<span style='color:#d29922'>Ⓒ</span> counters`. Every block that uses a shared block shows that badge on a line of its own under its name, badges in the order of their classes and one space apart. A box puts the line after a `<br/>`; a container wraps its whole title in `<div style='text-align:center'>...</div>`, because Mermaid aligns a container's second title line to the left. A shared block that uses another shared block shows that badge under its name too. In the manifest, the shared subsystem has the shared `class` and its `badge` letter.

**Why:** Lines to a block that everything uses cross the whole diagram and hide the lines that matter; a colored badge keeps the use visible without the tangle.
