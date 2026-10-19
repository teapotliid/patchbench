from obspy import UTCDateTime
from obspy.clients.fdsn import Client

def execute_case(request):
    client = Client(request["service_url"], _discover_services=False)
    inventory = client.get_stations(network=request["network"], station="A*", starttime=UTCDateTime(request["starttime"]), endtime=UTCDateTime(request["endtime"]), level="station")
    selected = inventory.select(network=request["network"], station=request["station"])
    station = selected[0][0]
    return {"network": selected[0].code, "station": station.code, "latitude": station.latitude, "longitude": station.longitude, "elevation_m": station.elevation}
