# Hardware block diagram rules

The hardware block diagram is a simplified view of the hardware: the processor and the devices it talks to directly. It is the first step towards the software block diagram. Every rule has an ID, the rule and why.

### HWB-01 Subject
The diagram shows the processor and the devices it talks to directly, and how each is connected. It shows no software.

**Why:** The physical parts come first and are the easiest to agree on; the software block diagram starts from them.

### HWB-02 One box for the processor
The processor is one box, titled with the processor or module from `brief/world.yaml`, with the `processor` class. Nothing is drawn inside it. Flash the firmware stores data in is a device on its bus, even when it sits inside the module. PSRAM is not: the firmware uses it as plain memory, so say it in the text above the diagram.

**Why:** Inside the processor is software, which belongs to the software block diagram. Flash the firmware stores data in needs code of its own, like any other device; memory used as plain RAM does not.

### HWB-03 One box per device the processor talks to
Each device in `hardware.devices` is one box outside the processor, with its name and the `device` class: every device the processor talks to directly, over wires or over its own radio. A party reached through another device is not drawn: a server behind a modem, or a PC behind a USB bridge, belongs to the context diagram.

**Why:** Each device the processor talks to directly needs code that talks to it; what lies beyond is another device's business.

### HWB-04 One line per connection
A device is joined to the processor by one line per bus it uses, labelled with the bus's peripheral (`UART2`, `SPI0/1`) or its kind in capitals. A modem on a UART and on GPIO gets two lines; a phone on the processor's Wi-Fi gets one labelled `Wi-Fi`. Lines have no arrows.

**Why:** Each communication method becomes code of its own; drawing each one shows what the software will have to talk to.

### HWB-05 Shared buses
A bus used by more than one device is marked: its devices get the `shared` class. Pins, ADC and PWM channels are exempt, because each device uses its own.

**Why:** A shared bus is a resource that needs care: one transfer at a time, locking, and the slowest device setting the pace.

### HWB-06 Details stay out
No pin numbers, voltages or wiring details: those stay in the brief and the schematic. A device's name may be its part name (`SIM7600G-H modem`); further part numbers stay out.

**Why:** The goal is to break the system into pieces small enough to fit in a box; details that matter to the system are kept elsewhere.

### HWB-07 Only what the brief says
Every box and line comes from `hardware` in `brief/world.yaml`. A device or bus the brief lacks becomes an open question. While the hardware is `open`, the diagram is not drawn: choosing hardware is a question for the developer.

**Why:** The brief is the ground truth; a diagram that adds facts would split it into two.

### HWB-08 Style by class
Boxes are styled only through the classes in this skill's `classes.yaml`. A new kind of box gets a new class there, never an inline style.

**Why:** The same class gives the same look in the hand-drawn and the generated diagram, so the two can be compared.
