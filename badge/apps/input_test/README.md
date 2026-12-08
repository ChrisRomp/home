# Input Test

Test the badge's touch controls, buttons, and motion input.

## Usage

Press buttons, touch the pads, and move the badge to see each input respond.
Hold it inverted for the printed gamepad layout, with the D-pad on the left.
The firmware rotates the screen and logical D-pad directions automatically.
No extra hardware is required.

The touch display uses the printed gamepad labels: **SE** = Select, **ST** =
Start, **B**, and **A**. These differ from the firmware's UI action names:

| Printed pad | Firmware action |
| --- | --- |
| Select | `BUTTON_MENU` |
| Start | `BUTTON_HOME` (touch only) |
| B | `BUTTON_SELECT` |
| A | `BUTTON_BACK` |

`badge.touched(action)` reports the capacitive pad; `badge.pressed()` and
`badge.held()` combine touch and switch inputs. The separate physical panel
reads the actual switch pins, so touching a pad does not light a physical
switch indicator. The `held` row uses gamepad labels for the combined actions.

For this diagnostic, the physical Home interrupt is disabled so that Home can
also be tested. **Press RESET once to exit.** NES and normal apps retain the
physical Home button's launcher behavior.

The palette uses `color.rgb()` directly because the installed 2026 firmware's
`brand` module does not supply the old `GRAY_*` or `GREEN_4` constants.
