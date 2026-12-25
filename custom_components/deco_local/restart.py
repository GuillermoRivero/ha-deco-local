"""Explicit, single-node restart using the pinned TMP transport."""

import json
import struct
from time import time


def main_payload(nodes):
    masters = [n for n in nodes if isinstance(n, dict) and n.get("role") == "master"]
    if len(masters) != 1:
        raise ValueError("Expected one main Deco")
    key = masters[0].get("device_id")
    if not isinstance(key, str) or not key.strip():
        raise ValueError("Missing main Deco identifier")
    return {"operation": "reboot", "params": {"device_list": [{"device_id": key}]}}


def reboot_main(client):
    # The pinned client's generic set() cannot encode the reboot operation field.
    # Limit this adapter to DEVICE_LIST_REBOOT and a freshly discovered master.
    from deco_local import tmp

    body = main_payload(client.get("device_list")["device_list"])
    body["config_version"] = int(time() * 1000)
    payload = json.dumps(body, separators=(",", ":")).encode()
    client._txid = (client._txid + 1) & 0xFFFF
    client._seq += 1
    opcode = 0x4016
    frame = tmp._biz_wrap(opcode, tmp.PT_PUSH, client._txid, payload, len(payload), 0)
    client._chan.sendall(tmp._tmp_wrap(client._seq, frame))
    try:
        packet = tmp._recv_tmp_packet(client._chan)
        _, _, code, kind, err, txid, _, total, offset = struct.unpack(">BBHBBHIII", packet[:20])
        if (code, kind, err, txid) != (opcode, tmp.PT_RESP, 0, client._txid):
            raise ValueError("Unexpected restart response")
        if offset or total != len(packet) - 20:
            raise ValueError("Incomplete restart response")
        if total and json.loads(packet[20:]).get("error_code", 0) != 0:
            raise ValueError("Restart rejected")
    finally:
        tmp.busy.begin("reboot", client.host)
