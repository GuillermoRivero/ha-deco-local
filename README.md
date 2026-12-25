<p align="center"><img src="custom_components/deco_local/brand/icon.png" width="104" height="104" alt="Deco Local"></p>

# Deco Local

[![Tests](https://github.com/GuillermoRivero/ha-deco-local/actions/workflows/tests.yml/badge.svg)](https://github.com/GuillermoRivero/ha-deco-local/actions/workflows/tests.yml) · [MIT](LICENSE) · **0.7.1 · Experimental**

**English** · [Español](README.es.md)

Monitor the main router and turn guest Wi-Fi on or off on a TP-Link Deco mesh from Home Assistant. One switch controls the 2.4 and 5 GHz guest bands together. The integration checks the router's actual state after each change. It communicates with the main Deco over your LAN using [deco-local](https://github.com/ukbodypilot/deco-local) and TMP. No Alexa or cloud API is used for control.

This is an independent community project, unaffiliated with TP-Link or the Home Assistant project.

## Traffic and client controls

The main device shows uptime, LED and night schedule, blocked devices, DHCP reservations, QoS configuration, client traffic totals and estimated daily and monthly usage. Each Deco, including new satellites, has two rate sensors. Client devices offer optional upload/download sensors and two optional switches. Find the device under **Deco Local → Entities**, show disabled entities and enable only the controls you need.

- **Block network access** disconnects the selected MAC. Turn it off to unblock. Requires block-list mode to add a block. Home Assistant and the Deco nodes are protected. Keep another way to reach the router. A changing private MAC can evade a block.
- **High priority** requests continuous QoS priority until turned off. Set bandwidth in the Deco app first. The integration leaves global QoS, limits and access mode unchanged. The controls use [local TMP client operations](https://github.com/averagenative/deco-local/blob/main/docs/WRITES.md). These writes have been simulated only. Check the router after a change.
- **Estimated saturation** turns on when upload or download reaches the configured percentage of its QoS limit for two consecutive samples (default 85%). The attributes show the leading clients in each direction. Configure the threshold under integration options. No bandwidth limits means no saturation reading. The sensor does not send notifications or change priorities.
- Client rates are sampled in KB/s. Totals sum online clients, excluding incomplete samples. Usage integrates adjacent upload and download samples at local calendar boundaries, skips large gaps and persists totals. These estimates can include LAN traffic and miss short bursts. They cannot measure the current capacity of a variable-rate WAN. Device names, MACs and IPs may appear in attributes and history.

## Band controls and recovery

The original guest switch still changes both bands together. Two additional guest switches control 2.4 and 5 GHz independently. A fresh read precedes each write. The integration checks both flags afterwards and never replays a write when the reply is lost. During the TMP apply window it waits for the local library lock to clear before connecting. A command can take several minutes.

The two main network switches and **Restart main Deco** are disabled by default. Enable them individually in Home Assistant only if you have another way to reach the router. Turning off the last main band is blocked. Saving wireless settings can disconnect clients even on other bands. Restarting the gateway can interrupt the entire network. Restart sends a single request to the current master. An acknowledgement does not confirm that it has finished rebooting.

Experimental controls use [WIRELESS_SET and DEVICE_LIST_REBOOT](https://github.com/averagenative/deco-local/blob/main/docs/WRITES.md). Restart relies on private transport helpers from the pinned dependency. The X55 test covered read-only discovery, the existing combined guest switch in previous versions and simulated individual writes and restarts. The new individual writes and restart have not been tested on physical hardware.

Each Deco also gets a LAN presence tracker on its existing device. A reachable master can be home during an Internet outage. An explicitly disconnected satellite is away. Missing node records are unavailable.

## Client presence

Each known MAC gets an optional device_tracker entity. In Deco Local, open Entities, show disabled entities and enable just the devices you want. Existing trackers remain untouched. Presence follows the Deco at the configured polling interval. Explicitly offline devices are away. Missing records are unavailable. A rotating private MAC can create multiple entries for one phone.

Online attributes include IP, MAC, hostname, network, Deco node, band, signal (dBm) and RX/TX link rates (Mbit/s) where supported. The optional client_list_speed read adds up_speed and down_speed in native TMP units (interpreted as KB/s). A missing reading is omitted. Client identifiers can appear in the registry and enabled entity history. Keep backups private.

## Mesh nodes

The existing device represents the main Deco and keeps its entities. Each satellite gets a separate device with model, hardware and firmware information and sensors based on its reported capabilities. Custom room names are decoded for node and client displays. Home Assistant keeps existing area assignments when you move a Deco. Update the device area manually after a move.

On M4R satellites that only return signal levels, the integration exposes one unitless level per active band. It skips missing dBm and link-rate sensors. Actual traffic readings remain separate. On upgrade, old unsupported sensors may be removed from the entity list once Home Assistant marks them as no longer provided.

- Mesh link and Internet connectivity are reported separately. The `connection_type` attribute lists the links reported by the Deco.
- Signal strength in dBm and receive and transmit rates in Mbit/s for 2.4 and 5 GHz. These are inter-node link rates, not live traffic or an Internet speed test.

Discovery reuses the router poll. If a node disappears from the response, its entities become unavailable until it returns. Missing or inactive bands do not report artificial zeroes. Identity survives room and IP changes.

## Router monitoring

Open the Deco Local device to see the guest switch and 12 new entities.

| Group | Data |
| --- | --- |
| Connectivity | Internet status reported by the main Deco, connection type, WAN and LAN IPv4 |
| Resources | Main router CPU and RAM usage (%) |
| Online clients | Total, main Wi-Fi, guest Wi-Fi, IoT, wired and other |

Under **Settings → Devices & services → Deco Local → Configure**, choose a polling interval from 60 to 3600 seconds (default 120). A poll uses one local TMP session. A missing metric becomes unavailable without zeroing the counts. Wired clients are counted once, even when the router also labels them as main. The WAN address may differ from your public IP behind NAT. IP addresses appear in Home Assistant and may be recorded in history.

## Compatibility

| Model | Hardware | Firmware | Evidence |
| --- | --- | --- | --- |
| Deco X55 | V3 | 1.7.5 | Guest switch tested on Home Assistant 2026.12.3. Telemetry read on a three-node X55 mesh with two wireless satellites. |
| Deco M4R (EU) | V1 and V2 | - | Read-only satellite telemetry on an X55 mesh, including signal levels and traffic. |
| Other models or firmware | — | — | Untested. Report results with the exact revision. |

The upstream library classifies this write as unverified. Band controls send only the selected network enable flags. There is no 6 GHz control, built-in timer, QR code or custom voice command in this version.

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

The switch is on if either guest band is active. The attributes `guest_2_4_ghz` and `guest_5_ghz` show each band. If `partial` is true, the bands disagree. Home Assistant polls every two minutes by default. If a change cannot be confirmed, the switch becomes unavailable. Wait at least two minutes and check the Deco app before retrying. Some firmware temporarily closes TMP after a write.

You can keep your existing device trackers. Avoid overlapping writes from other integrations. Removing Deco Local does not turn off guest Wi-Fi.

## Contribute

Run `python -m unittest discover -s tests -v` from the repository root. Tests use simulated responses and need no credentials or network. [Report a bug or suggest a feature](https://github.com/GuillermoRivero/ha-deco-local/issues/new/choose) in English or Spanish. Never post credentials, network identifiers, QR codes or unredacted logs.
