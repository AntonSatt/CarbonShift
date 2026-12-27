// Where things are: the projection, the areas and distances

// Web Mercator in units that are fine enough to zoom in on a city
export const WIDTH = 8000;
const [NORTH, SOUTH] = [78, -57];
const radius = WIDTH / (2 * Math.PI);
const northing = (lat) => radius * Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
export const HEIGHT = Math.round(northing(NORTH) - northing(SOUTH));
export const project = (lat, lon) => [((lon + 180) / 360) * WIDTH, northing(NORTH) - northing(lat)];

// West, south, east, north
export const AREAS = {
  Europe: [-11, 35, 32, 64],
  Americas: [-126, -36, -34, 56],
  "Asia Pacific": [33, -45, 179, 47],
  World: [-126, -45, 179, 66],
};
export function inArea({ lat, lon }, area) {
  const [west, south, east, north] = AREAS[area];
  return lon >= west && lon <= east && lat >= south && lat <= north;
}

// Great circle distance between two points with lat and lon
export function kilometres(a, b) {
  const rad = (degrees) => (degrees * Math.PI) / 180;
  const h =
    Math.sin(rad(b.lat - a.lat) / 2) ** 2 +
    Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(rad(b.lon - a.lon) / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

// Points closer than the distance share one group, led by the first
export function groups(points, distance) {
  const found = [];
  for (const point of points) {
    const near = !point.alone && found.find((g) => !g[0].alone && Math.hypot(g[0].x - point.x, g[0].y - point.y) < distance);
    if (near) near.push(point);
    else found.push([point]);
  }
  return found;
}
