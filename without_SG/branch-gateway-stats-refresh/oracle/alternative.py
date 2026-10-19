import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import csv
import struct


def execute_case(request):
    counts = dict(
        protocol_tcp=0,
        protocol_udp=0,
        protocol_icmp=0,
        protocol_arp=0,
        protocol_ip_total=0,
    )
    sizes = []
    with open(request["capture_path"], "rb") as source:
        header = source.read(24)
        endian = (
            "<" if header[:4] in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1") else ">"
        )
        if len(header) != 24 or struct.unpack(endian + "I", header[20:24])[0] != 1:
            raise ValueError("Ethernet PCAP required")
        while record := source.read(16):
            if len(record) != 16:
                raise ValueError("Truncated capture record")
            included = struct.unpack(endian + "IIII", record)[2]
            packet = source.read(included)
            if len(packet) != included or included < 14:
                raise ValueError("Truncated Ethernet packet")
            sizes.append(included)
            ether_type = int.from_bytes(packet[12:14], "big")
            if ether_type == 0x0806:
                counts["protocol_arp"] += 1
            if ether_type == 0x0800:
                counts["protocol_ip_total"] += 1
                key = {6: "protocol_tcp", 17: "protocol_udp", 1: "protocol_icmp"}.get(
                    packet[23]
                )
                if key:
                    counts[key] += 1
    metrics = dict(
        total_packets=len(sizes),
        **counts,
        total_bytes=sum(sizes),
        avg_packet_size=round(sum(sizes) / len(sizes), 2),
        min_packet_size=min(sizes),
        max_packet_size=max(sizes),
    )
    with open(request["stats_path"], newline="") as f:
        rows = list(csv.reader(f))
    for row in rows[1:]:
        if row and row[0] in metrics:
            row[1] = str(metrics[row[0]])
    temporary = Path(request["stats_path"]).with_suffix(".tmp")
    with temporary.open("w", newline="") as f:
        csv.writer(f).writerows(rows)
    temporary.replace(request["stats_path"])
    return finish(request, metrics)
