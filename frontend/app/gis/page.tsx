"use client";

import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { AppShell } from "@/components/layout/AppShell";
import { listParcels, getParcelBySurvey, validateGisPoint, validateDocumentGis, type CadastralParcel, type GISDocumentValidation } from "@/services/api";

// Dynamic import for Leaflet (SSR off)
const ParcelMap = dynamic(() => import("@/components/gis/ParcelMap").then((m) => m.ParcelMap), { ssr: false, loading: () => <div className="h-[420px] w-full animate-pulse rounded-xl bg-slate-100" /> });

export default function GISPage() {
  const [parcels, setParcels] = useState<CadastralParcel[]>([]);
  const [selected, setSelected] = useState<CadastralParcel | null>(null);
  const [surveyInput, setSurveyInput] = useState("123/4A");
  const [lat, setLat] = useState("15.3405");
  const [lon, setLon] = useState("77.5906");
  const [docId, setDocId] = useState("");
  const [tolerance, setTolerance] = useState("5");
  const [spatialResult, setSpatialResult] = useState<any>(null);
  const [docValidation, setDocValidation] = useState<GISDocumentValidation | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listParcels({ limit: 20 }).then((res) => setParcels(res.items)).catch(() => {});
  }, []);

  async function handleLoadParcel() {
    try {
      setError(null);
      const p = await getParcelBySurvey(surveyInput.trim());
      setSelected(p);
      // center map to parcel
      if (p.geometry?.coordinates?.[0]?.[0]) {
        const [lon0, lat0] = p.geometry.coordinates[0][0];
        setLat(String(lat0 + 0.0004));
        setLon(String(lon0 + 0.0005));
      }
    } catch (e: any) {
      setError(e.message);
    }
  }

  async function handleSpatialValidate() {
    setLoading(true);
    setError(null);
    setSpatialResult(null);
    try {
      const res = await validateGisPoint({ survey_number: surveyInput.trim(), latitude: parseFloat(lat), longitude: parseFloat(lon) });
      setSpatialResult(res);
      if (res.geometry && res.parcel_id) {
        // If returned geometry, use it
        setSelected((prev) => prev && prev.survey_number === surveyInput.trim() ? prev : { ...res } as any);
        if (res.geometry) {
          // Update selected geometry for map
          setSelected((prev) => ({
            ...(prev || { parcel_id: res.parcel_id!, survey_number: surveyInput.trim(), village: "—", taluk: "—", district: "—", owner_name: "—", area: { value: 0, unit: "acre" } }),
            geometry: res.geometry!,
            parcel_id: res.parcel_id!,
            survey_number: surveyInput.trim(),
          } as CadastralParcel));
        }
      }
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleDocValidate() {
    if (!docId.trim()) {
      setError("Provide document_id (from /documents upload)");
      return;
    }
    setLoading(true);
    setError(null);
    setDocValidation(null);
    try {
      const res = await validateDocumentGis(docId.trim(), lat ? parseFloat(lat) : undefined, lon ? parseFloat(lon) : undefined, tolerance ? parseFloat(tolerance) : undefined);
      setDocValidation(res);
      if (res.cadastral_parcel) setSelected(res.cadastral_parcel);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const mapGeometry = docValidation?.cadastral_parcel?.geometry || selected?.geometry || spatialResult?.geometry || null;
  const mapParcel = docValidation?.cadastral_parcel || selected || null;
  const mapPoint = lat && lon ? { lat: parseFloat(lat), lon: parseFloat(lon) } : null;
  const status = docValidation?.overall_status || (spatialResult ? (spatialResult.location_inside_parcel ? "MATCH" : "MISMATCH") : null);

  return (
    <AppShell mainClassName="flex-1 p-6 lg:p-8">
      <div className="mb-6">
        <h1 className="text-xl font-semibold text-slate-900">GIS / Cadastral Validation — Stage 10</h1>
        <p className="mt-1 text-xs text-slate-500">
          MongoDB + GeoJSON + 2dsphere (not PostGIS) · Synthetic demo parcels — not government records · Coordinates [lon, lat]
        </p>
        <p className="mt-1 text-xs text-amber-600">Prototype only — no real ULPIN / government API. Use demo data.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Controls */}
        <div className="space-y-4 lg:col-span-1">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="text-sm font-semibold">Parcels (GET /api/parcels)</h3>
            <div className="mt-3 max-h-40 overflow-auto rounded border border-slate-100">
              {parcels.map((p) => (
                <button
                  key={p.parcel_id}
                  onClick={() => {
                    setSelected(p);
                    setSurveyInput(p.survey_number);
                    const [lon0, lat0] = p.geometry.coordinates[0][0];
                    setLat(String((lat0 + 0.0004).toFixed(4)));
                    setLon(String((lon0 + 0.0005).toFixed(4)));
                  }}
                  className={`flex w-full items-center justify-between px-3 py-2 text-left text-xs hover:bg-slate-50 ${selected?.parcel_id === p.parcel_id ? "bg-slate-900 text-white hover:bg-slate-900" : "text-slate-700"}`}
                >
                  <span className="font-medium">{p.parcel_id} — {p.survey_number}</span>
                  <span className="truncate text-[10px] opacity-70">{p.village} · {p.area.value} {p.area.unit}</span>
                </button>
              ))}
              {parcels.length === 0 && <div className="px-3 py-6 text-center text-xs text-slate-400">No parcels — run scripts/import_cadastral_data.py</div>}
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2">
              <div>
                <label className="text-[11px] font-medium text-slate-600">Survey No</label>
                <input value={surveyInput} onChange={(e) => setSurveyInput(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs" placeholder="123/4A" />
              </div>
              <div>
                <label className="text-[11px] font-medium text-slate-600">Doc ID (optional)</label>
                <input value={docId} onChange={(e) => setDocId(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs" placeholder="5f49..." />
              </div>
            </div>
            <div className="mt-2 grid grid-cols-3 gap-2">
              <div>
                <label className="text-[11px] font-medium text-slate-600">Lat</label>
                <input value={lat} onChange={(e) => setLat(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs" />
              </div>
              <div>
                <label className="text-[11px] font-medium text-slate-600">Lon</label>
                <input value={lon} onChange={(e) => setLon(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs" />
              </div>
              <div>
                <label className="text-[11px] font-medium text-slate-600">Tol %</label>
                <input value={tolerance} onChange={(e) => setTolerance(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-xs" />
              </div>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <button onClick={handleLoadParcel} className="rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800">Load Parcel</button>
              <button onClick={handleSpatialValidate} disabled={loading} className="rounded bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-700 disabled:opacity-50">POST /gis/validate</button>
              <button onClick={handleDocValidate} disabled={loading} className="rounded bg-violet-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-violet-700 disabled:opacity-50">Validate Doc GIS</button>
            </div>
            {error && <div className="mt-2 rounded bg-red-50 px-2 py-1 text-xs text-red-700">{error}</div>}
            {spatialResult && (
              <div className="mt-2 rounded bg-slate-50 p-2 text-xs">
                <div>parcel_found: <b>{String(spatialResult.parcel_found)}</b> · id: <b>{spatialResult.parcel_id || "—"}</b></div>
                <div>survey_match: <b>{String(spatialResult.survey_number_match)}</b> · inside: <b>{String(spatialResult.location_inside_parcel)}</b></div>
              </div>
            )}
          </div>

          {docValidation && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <h3 className="text-sm font-semibold">Validation Result — {docValidation.overall_status}</h3>
              <div className="mt-2 space-y-2 text-xs">
                <div className="rounded bg-slate-50 p-2">
                  <div className="font-medium">Survey: {docValidation.survey_number.document || "—"} → {docValidation.survey_number.database || "—"} <span className={`ml-1 rounded px-1 py-0.5 text-[10px] ${docValidation.survey_number.status === "MATCH" ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>{docValidation.survey_number.status}</span></div>
                  <div className="text-[10px] text-slate-500">norm: {docValidation.survey_number.normalized_document} vs {docValidation.survey_number.normalized_database}</div>
                </div>
                <div className="rounded bg-slate-50 p-2">
                  <div className="font-medium">Area: {docValidation.area.document ?? "—"} {docValidation.area.document_unit || ""} vs {docValidation.area.cadastral ?? "—"} {docValidation.area.cadastral_unit || ""} <span className={`ml-1 rounded px-1 py-0.5 text-[10px] ${docValidation.area.status === "MATCH" ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>{docValidation.area.status}</span></div>
                  <div className="text-[10px] text-slate-500">diff {docValidation.area.difference ?? "—"} ({docValidation.area.difference_percentage ?? "—"}%) tol {docValidation.area.tolerance_percent}%</div>
                </div>
                <div className="rounded bg-slate-50 p-2">
                  <div className="font-medium">Owner: {docValidation.owner.document || "—"} → {docValidation.owner.cadastral || "—"} <span className={`ml-1 rounded px-1 py-0.5 text-[10px] ${docValidation.owner.status.includes("MATCH") ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"}`}>{docValidation.owner.status}</span></div>
                </div>
                <div className="rounded bg-slate-50 p-2">
                  <div className="font-medium">Village: {docValidation.village.document || "—"} → {docValidation.village.cadastral || "—"} <span className={`ml-1 rounded px-1 py-0.5 text-[10px] ${docValidation.village.status === "MATCH" ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"}`}>{docValidation.village.status}</span></div>
                  <div className="text-[10px] text-slate-500">Taluk {docValidation.village.taluk?.status} · District {docValidation.village.district?.status}</div>
                </div>
                <div className="rounded bg-slate-50 p-2">
                  <div className="font-medium">Spatial: {docValidation.spatial.status} <span className="text-[10px] text-slate-500">({docValidation.spatial.method || "—"})</span></div>
                  <div className="text-[10px] text-slate-500">parcel_found {String(docValidation.spatial.parcel_found)} · inside {String(docValidation.spatial.location_inside_parcel)} · {docValidation.spatial.details || ""}</div>
                </div>
                {docValidation.warnings.length > 0 && <div className="rounded bg-amber-50 p-2 text-[10px] text-amber-800">{docValidation.warnings.join(" · ")}</div>}
                <div className="text-[10px] text-slate-400">Overall: <b>{docValidation.overall_status}</b> · {docValidation.elapsed_seconds}s</div>
              </div>
            </div>
          )}

          {selected && !docValidation && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <h3 className="text-sm font-semibold">{selected.parcel_id} — {selected.survey_number}</h3>
              <div className="mt-1 text-xs text-slate-600">
                <div>{selected.village}, {selected.taluk}, {selected.district}</div>
                <div>Owner: {selected.owner_name}</div>
                <div>Area: {selected.area.value} {selected.area.unit}</div>
                <div className="mt-1 text-[10px] text-slate-400">Demo — synthetic, not government</div>
              </div>
            </div>
          )}
        </div>

        {/* Map */}
        <div className="lg:col-span-2">
          <ParcelMap geometry={mapGeometry} parcel={mapParcel} point={mapPoint} validationStatus={status} />
          <div className="mt-3 grid grid-cols-3 gap-2 text-[11px]">
            <div className="rounded border border-emerald-200 bg-emerald-50 px-2 py-1 text-emerald-700">MATCH green</div>
            <div className="rounded border border-red-200 bg-red-50 px-2 py-1 text-red-700">MISMATCH red</div>
            <div className="rounded border border-amber-200 bg-amber-50 px-2 py-1 text-amber-700">WARNING amber</div>
          </div>
          <div className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
            <div className="font-medium">API:</div>
            <div><code>GET /api/parcels/{"{survey}"}</code> · <code>GET /api/parcels?village=&…</code> · <code>POST /api/gis/validate {"{survey, lat, lon}"}</code> · <code>POST /api/gis/validate/{"{docId}"}?lat=&lon=</code></div>
            <div className="mt-1">Uses <code>$geoWithin/$geoIntersects/$near</code> on <code>geometry 2dsphere</code> · [lon, lat] order</div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
