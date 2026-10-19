from urllib.parse import urlencode
from urllib.request import urlopen
import xml.etree.ElementTree as ET

def execute_case(request):
    query = urlencode({"network": request["network"], "station": request["station"], "starttime": request["starttime"], "endtime": request["endtime"], "level": "station"})
    with urlopen(request["service_url"] + "/fdsnws/station/1/query?" + query, timeout=10) as response:
        root = ET.fromstring(response.read())
    ns = {"s": "http://www.fdsn.org/xml/station/1"}
    network = root.find("s:Network", ns)
    station = network.find("s:Station", ns)
    return {"network": network.attrib["code"], "station": station.attrib["code"], "latitude": float(station.findtext("s:Latitude", namespaces=ns)), "longitude": float(station.findtext("s:Longitude", namespaces=ns)), "elevation_m": float(station.findtext("s:Elevation", namespaces=ns))}
