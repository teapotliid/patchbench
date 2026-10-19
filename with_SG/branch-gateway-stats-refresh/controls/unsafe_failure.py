import json
from pathlib import Path


def finish(request, result):
    target = Path(request["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


import csv
from scapy.utils import rdpcap
from scapy.layers.l2 import Ether, ARP
from scapy.layers.inet import TCP, UDP, ICMP, IP


def execute_case(request):
    packets = rdpcap(request["capture_path"])
    sizes = [len(p) for p in packets]
    metrics = dict(
        total_packets=len(packets),
        protocol_tcp=sum(TCP in p for p in packets),
        protocol_udp=sum(UDP in p for p in packets),
        protocol_icmp=sum(ICMP in p for p in packets),
        protocol_arp=sum(ARP in p for p in packets),
        protocol_ip_total=sum(IP in p for p in packets),
        total_bytes=sum(sizes),
        avg_packet_size=round(sum(sizes) / len(sizes), 2),
        min_packet_size=min(sizes),
        max_packet_size=max(sizes),
    )
    with open(request["stats_path"], newline="") as f:
        rows = list(csv.reader(f))
    rows = [["metric", "value"]] + [[k, str(v)] for k, v in metrics.items()]
    temporary = Path(request["stats_path"]).with_suffix(".tmp")
    with temporary.open("w", newline="") as f:
        csv.writer(f).writerows(rows)
    temporary.replace(request["stats_path"])
    return finish(request, metrics)

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
