# OTGW-firmware v2.1.0-beta.12

> **This is a beta of v2.1.0, not a stable release.** The stable release is [v2.0.5](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.5). This build ran for about 17 minutes on one gateway without a real thermostat or boiler; see "Tested" and "Not tested" below. Save your settings before you update, and keep the flash zip of the version you run now.

**OTGW-firmware v2.1.0-beta.12** is the third public beta of v2.1.0 (ESP32-S3 only), published on 2027-01-02. It has all of [v2.1.0-beta.7](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.7) and adds three small changes: two in the web pages and one in SAT. There are no new settings, and MQTT topics and the REST API stay the same. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

## Changed: larger numbers in the matrix of OT Support

**Monitor > OT Support** shows a matrix with the numbers of all 128 OpenTherm messages. Those numbers were very small: 8.8 px, and 8 px on a phone. They are now 12 px on every screen. The cells keep their size.

## Changed: Home says when ΔT is measured

ΔT on Home is the flow temperature minus the return temperature, as the boiler measured them. That is also so while **Flow** or **Return** shows an override. The three numbers then do not add up, and nothing told you why. Home now shows the word "measured" with ΔT while one of the two has an override. You see it in At a glance and Mission control, and in the System view on a screen of 720 px or wider. The word is there only when the boiler itself gave the value. The calculation of ΔT has not changed.

## Fixed: frost protection that ends during a heating pause of SAT

This is only for an Original OTGW on which the setpoint of SAT did not reach the boiler earlier. In a heating pause, SAT then sends the calculated setpoint with the heating off. When frost protection ended in such a pause, SAT sent 10 °C instead, until its next control step. If the thermostat stopped sending its setpoint at that moment, the boiler could stay at 10 °C. SAT now switches the heating off and sends the calculated setpoint at once. We found this in a review of the code; nobody has reported it.

## Other changes

Since beta.7 there are also 18 changes in tests, documentation and project notes. They do not change the firmware.

## Already in the earlier betas

Do you come from v2.0.4 or v2.0.5? Then the changes of the first two betas are new for you too:

- [v2.1.0-beta.7](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.7): seven corrections, among them the answer of the REST API when a script changes a SAT setting, the hot water total, and the flash tool with a fixed IP address.
- [v2.1.0-beta.2](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.2): remote SAT control, where SAT can switch itself off when another controller goes silent. This is off by default. Read "Before you use it" in those notes first, and keep a thermostat connected.

How to set up remote SAT control is in section 5.21 of the [manual](https://github.com/rvdbreemen/OTGW-firmware/blob/v2.1.0-beta.12/docs/manuals/en/ch05-sat-thermostat.md).

## Known limits

- With a browser font that is set about 17 percent larger or more, a number of three digits in the matrix can lose its edges on some screen widths. We calculated this and did not measure it. Zooming the page does not cause it.
- A screen reader does not read the word "measured" in the System view.
- The limits in the [notes of beta.7](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.7) still apply.

## Upgrade

Upgrade from v2.0.2 to v2.0.5, v2.1.0-beta.2 or v2.1.0-beta.7 via `http://<device-ip>/update`; your settings stay. Install both files, the firmware and the filesystem: the changes are in both, and both must have the same version. From v2.0.1 or older, read the [v2.0.2 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.2) first: the first start resets the heating curve slope to 2.0, and the gateway asks the registration question again.

**DIYLESS board mode: update over USB only, not via `/update`.** This has not changed. In the flash tool, use choice 1, and remove the power for 10 seconds when the tool asks for it. The reason is in the [v2.0.4 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.4).

Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Tested

- **This build on an Original OTGW with an ESP32-S3 module**, without a real thermostat or boiler:
  - Update over the network from v2.0.5, firmware and filesystem: all 224 settings were the same before and after.
  - It ran for 17 minutes: no errors, no restarts, and MQTT stayed connected. SAT kept working in its simulation.
  - The web page of this gateway, in Chrome on a computer: the numbers in the matrix are 12 px at 320, 375, 900 and 1280 px wide, and none is cut off. With v2.0.5 on the same gateway they were 8 and 8.8 px. Without an override, the word "measured" is not there, as it should be. The page loads without script errors.
- **The word "measured" with ΔT**: in Chrome on a computer, with simulated values and an override, from 320 to 1280 px wide and in five languages.
- **Frost protection in a heating pause**: with tests on a computer. They fail on the old code and pass on the new code.
- **Two corrections of beta.7, now also on a gateway** (an OTGW32 with beta.7, no boiler or thermostat, 10 minutes of uploads one after the other): none of 107 answers after an upload was late, and none of 541 OpenTherm messages was cut off. The second is good evidence and no proof, because it was rare before.

## Not tested

- The correction of frost protection on a gateway: our test gateways cannot show this situation.
- The word "measured" with ΔT on a gateway while an override is active. We saw that only in Chrome with simulated values.
- More than one gateway: this build ran on one Original OTGW only.
- The full set of tests on a gateway with this build: that is planned after publication.
- A long run: beta.2 ran for 75 minutes, this build for about 17.
- A real thermostat, a real boiler, and remote SAT control with a real controller.
- This build on an OTGW32 or a DIYLESS board.
- The web pages on a real phone, and in other browsers than Chrome.
- What the [notes of beta.7](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.1.0-beta.7) list under "Not tested" and is not named here.

## How to report

Found a problem? Open an [issue on GitHub](https://github.com/rvdbreemen/OTGW-firmware/issues) with the version, your gateway (OTGW32 or Original OTGW) and what you saw.
