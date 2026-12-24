<p align="center"><img src="custom_components/deco_local/brand/icon.png" width="104" height="104" alt="Deco Local"></p>

# Deco Local

[![Tests](https://github.com/GuillermoRivero/ha-deco-local/actions/workflows/tests.yml/badge.svg)](https://github.com/GuillermoRivero/ha-deco-local/actions/workflows/tests.yml) · [MIT](LICENSE) · **0.1.0 · Experimental**

**English** · [Español](README.es.md)

Turn guest Wi-Fi on or off on a TP-Link Deco mesh from Home Assistant. One switch controls the 2.4 and 5 GHz guest bands together. The integration checks the router's actual state after each change. It communicates with the main Deco over your LAN using [deco-local](https://github.com/ukbodypilot/deco-local) and TMP. No Alexa or cloud API is used for control.

This is an independent community project, unaffiliated with TP-Link or the Home Assistant project.

## Compatibility

| Model | Hardware | Firmware | Evidence |
| --- | --- | --- | --- |
| Deco X55 | V3 | 1.7.5 | Both bands read through the integration. On and off verified separately with the same TMP client on one router. |
| Other models or firmware | — | — | Untested. Report results with the exact revision. |

The full Marketplace installation and switch operation inside Home Assistant still need end-to-end testing. The upstream library classifies this write as unverified. Only the guest enable flags are sent. There is no 6 GHz control, built-in timer, QR code or custom voice command in this version.

## Before you install

- Requires Home Assistant Core 2026.12.0 or later, a configured guest network and a reachable main Deco with TMP over SSH (TCP 20001).
- **Use a trusted LAN.** The client does not verify the router's SSH host key. Confirm the main Deco's address before entering the owner's TP-Link ID and password. Protect your Home Assistant configuration and backups, which contain these credentials.
- Installation and updates may download software from GitHub and PyPI. The router control path is local. Operation during a WAN outage has not yet been tested.

## Install from Marketplace

[![Open Deco Local in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=GuillermoRivero&repository=ha-deco-local&category=integration)

This repository is available by link, outside the default catalog. The button opens your own Home Assistant instance. You can also add it manually.

1. Open **Settings → Marketplace → Add from link**. Connect GitHub if prompted.
2. Paste `https://github.com/GuillermoRivero/ha-deco-local` and choose **Integration** if prompted. Select **Add**, open **Deco Local** and install it. Restart Home Assistant if requested.
3. Go to **Settings → Devices & services → Add integration → Deco Local**. Enter the private IPv4 address of the main Deco and the owner's credentials.
4. Check the switch against the Deco app before using it. **Turning it off disconnects guests.** Schedule a first test when nobody needs the guest network.

For development, copy only [custom_components/deco_local](custom_components/deco_local) into the Home Assistant configuration directory under `custom_components/deco_local`, restart and continue at step 3.

## Reading the switch

The switch is on if either guest band is active. The attributes `guest_2_4_ghz` and `guest_5_ghz` show each band. If `partial` is true, the bands disagree. Home Assistant polls every two minutes. If a change cannot be confirmed, the switch becomes unavailable. Wait at least two minutes and check the Deco app before retrying. Some firmware temporarily closes TMP after a write.

You can keep your existing device trackers. Avoid overlapping writes from other integrations. Removing Deco Local does not turn off guest Wi-Fi.

## Contribute

Run `python -m unittest discover -s tests -v` from the repository root. Tests use simulated responses and need no credentials or network. [Report a bug or suggest a feature](https://github.com/GuillermoRivero/ha-deco-local/issues/new/choose) in English or Spanish. Never post credentials, network identifiers, QR codes or unredacted logs.
