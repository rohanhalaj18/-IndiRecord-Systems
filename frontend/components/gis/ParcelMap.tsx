"use client";

import { useEffect } from "react";
import { MapContainer, TileLayer, Polygon, Marker, Popup, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import L from "leaflet";

// Fix default icon issue with Next.js
// @ts-ignore
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon-2x.png",
  iconUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-icon.png",
  shadowUrl: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/images/marker-shadow.png",
});

type Props = {
  geometry?: { type: string; coordinates: any } | null;
  parcel?: { parcel_id: string; survey_number: string; village: string; owner_name: string; area: { value: number; unit: string } } | null;
  point?: { lat: number; lon: number } | null;
  validationStatus?: string | null;
};

function FitBounds({ geometry, point }: { geometry: any; point?: any }) {
  const map = useMap();
  useEffect(() => {
    if (geometry?.type === "Polygon" && geometry.coordinates?.[0]) {
      const latlngs = geometry.coordinates[0].map(([lon, lat]: [number, number]) => [lat, lon] as [number, number]);
      const bounds = L.latLngBounds(latlngs);
      if (point) bounds.extend([point.lat, point.lon]);
      map.fitBounds(bounds, { padding: [20, 20] });
    } else if (point) {
      map.setView([point.lat, point.lon], 15);
    }
  }, [geometry, point, map]);
  return null;
}

export function ParcelMap({ geometry, parcel, point, validationStatus }: Props) {
  // Default center: Karnataka (Raichur)
  const defaultCenter: [number, number] = [15.34, 77.59];
  const hasGeometry = geometry?.type === "Polygon" && geometry.coordinates?.[0]?.length > 0;

  // Convert GeoJSON [lon,lat] to Leaflet [lat,lon]
  const polygonPositions: [number, number][] | null = hasGeometry
    ? geometry.coordinates[0].map(([lon, lat]: [number, number]) => [lat, lon] as [number, number])
    : null;

  const fillColor = validationStatus === "MATCH" ? "#16a34a" : validationStatus === "MISMATCH" ? "#dc2626" : validationStatus === "WARNING" ? "#eab308" : "#3b82f6";

  return (
    <div className="h-[420px] w-full overflow-hidden rounded-xl border border-slate-200">
      <MapContainer
        center={polygonPositions ? polygonPositions[0] : point ? [point.lat, point.lon] : defaultCenter}
        zoom={hasGeometry ? 16 : point ? 15 : 8}
        style={{ height: "100%", width: "100%" }}
        scrollWheelZoom={false}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {polygonPositions && (
          <Polygon positions={polygonPositions} pathOptions={{ color: fillColor, fillColor, fillOpacity: 0.25, weight: 2 }}>
            <Popup>
              <div className="text-xs">
                <div className="font-semibold">{parcel?.parcel_id} — {parcel?.survey_number}</div>
                <div>{parcel?.village} · {parcel?.owner_name}</div>
                <div>Area: {parcel?.area.value} {parcel?.area.unit}</div>
                {validationStatus && <div className="mt-1 font-medium" style={{ color: fillColor }}>{validationStatus}</div>}
                <div className="mt-1 text-[10px] text-slate-500">GeoJSON [lon,lat] · 2dsphere</div>
              </div>
            </Popup>
          </Polygon>
        )}
        {point && <Marker position={[point.lat, point.lon]}><Popup>Query point<br />{point.lat.toFixed(4)}, {point.lon.toFixed(4)}</Popup></Marker>}
        {(hasGeometry || point) && <FitBounds geometry={geometry} point={point} />}
      </MapContainer>
    </div>
  );
}
