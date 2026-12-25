from html import escape

from .config import load
from .database import utc


def settings(config, key):
    camera = config.cameras[key]
    c = load(camera.profile) if camera.profile else config.model_copy(deep=True)
    c.camera_id = key
    c.database = config.database
    c.evidence = config.evidence
    c.cameras = config.cameras
    c.output = config.output.with_name(key + ".mp4")
    return c


def locations(c, db):
    import folium

    first = next(iter(c.cameras.values()))
    m = folium.Map(location=[first.lat, first.lon], zoom_start=c.map_zoom)
    for key, camera in c.cameras.items():
        row = db.execute(
            "SELECT ts,vehicles,people FROM live WHERE id=?", (key,)
        ).fetchone()
        info = "No recent update"
        if row and utc().timestamp() - row[0] < c.map_refresh_s * 2:
            info = f"{row[1]} vehicles, {row[2]} people"
        folium.Marker(
            [camera.lat, camera.lon], tooltip=f"{escape(camera.name)} · {info}"
        ).add_to(m)
    if len(c.cameras) > 1:
        m.fit_bounds([[v.lat, v.lon] for v in c.cameras.values()])
    return m.get_root().render()
