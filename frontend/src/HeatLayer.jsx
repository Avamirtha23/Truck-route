import { useEffect } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet.heat";

export default function HeatLayer({points}) {
  const map = useMap();
  useEffect(() => {
    const layer = L.heatLayer(points, {radius:28, blur:20, maxZoom:10, minOpacity:.35});
    layer.addTo(map);
    return () => map.removeLayer(layer);
  }, [map, points]);
  return null;
}
