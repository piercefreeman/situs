import React, { useMemo, useRef, useState } from "react";
import type { StreetScheduleCoordinateLookupResult } from "../../../_server/controllers";
import { useServer } from "./_server/useServer";

type TableState = {
  rows: ReturnType<typeof useServer>["rows"];
  total_count: number;
  page: number;
  page_size: number;
  search: string;
};

const weekLabels = ["W1", "W2", "W3", "W4", "W5"];
const relativeDirectionMatches: Record<string, string[]> = {
  north: ["north"],
  northeast: ["northeast", "north", "east"],
  east: ["east"],
  southeast: ["southeast", "south", "east"],
  south: ["south"],
  southwest: ["southwest", "south", "west"],
  west: ["west"],
  northwest: ["northwest", "north", "west"],
};

const normalizeDirection = (value: string | null | undefined) =>
  value?.replace(/\s+/g, "").toLowerCase() ?? "";

const formatMeters = (value: number) =>
  value >= 10 ? `${Math.round(value)}m` : `${value.toFixed(1)}m`;

const isSideMatch = (
  blockSide: string | null,
  relativeDirection: string | null,
) => {
  if (!relativeDirection) {
    return true;
  }

  const normalizedBlockSide = normalizeDirection(blockSide);
  if (!normalizedBlockSide) {
    return false;
  }

  const normalizedRelativeDirection = normalizeDirection(relativeDirection);
  const matchingSides = relativeDirectionMatches[normalizedRelativeDirection] ?? [
    normalizedRelativeDirection,
  ];
  return matchingSides.includes(normalizedBlockSide);
};

const StreetScheduleAdmin = () => {
  const serverState = useServer();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [tableState, setTableState] = useState<TableState>({
    rows: serverState.rows,
    total_count: serverState.total_count,
    page: serverState.page,
    page_size: serverState.page_size,
    search: serverState.search,
  });
  const [searchText, setSearchText] = useState(serverState.search);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isSearching, setIsSearching] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isLocating, setIsLocating] = useState(false);
  const [latitudeText, setLatitudeText] = useState("37.7775");
  const [longitudeText, setLongitudeText] = useState("-122.4163");
  const [lookupResult, setLookupResult] =
    useState<StreetScheduleCoordinateLookupResult | null>(null);
  const [statusText, setStatusText] = useState("");
  const [errorText, setErrorText] = useState("");

  const totalPages = Math.max(
    1,
    Math.ceil(tableState.total_count / tableState.page_size),
  );
  const firstRow = tableState.total_count
    ? (tableState.page - 1) * tableState.page_size + 1
    : 0;
  const lastRow = Math.min(
    tableState.page * tableState.page_size,
    tableState.total_count,
  );
  const lookupPathRows = lookupResult?.rows ?? [];
  const lookupRows = lookupPathRows.filter((row) =>
    isSideMatch(row.block_side, lookupResult?.relative_direction ?? null),
  );
  const lookupRow = lookupRows[0] ?? lookupPathRows[0] ?? null;
  const coordinateSample = lookupRow?.line_coordinates
    ?.slice(0, 4)
    .map((coordinate) => coordinate.toFixed(6))
    .join(", ");
  const lookupDistanceLabel =
    lookupResult?.distance_meters != null
      ? formatMeters(lookupResult.distance_meters)
      : null;
  const lookupMaxDistanceLabel = lookupResult
    ? formatMeters(lookupResult.max_distance_meters)
    : "25m";
  const lookupEmptyMessage =
    lookupResult?.indexed_path_count && lookupResult.indexed_path_count > 0
      ? `No indexed street path is within ${lookupMaxDistanceLabel} of this point.`
      : "No imported street schedule rows have line coordinates.";

  const selectedFileLabel = useMemo(() => {
    if (!selectedFile) {
      return "No file selected";
    }
    return selectedFile.name;
  }, [selectedFile]);

  const applyTableState = (nextState: TableState) => {
    setTableState(nextState);
    setSearchText(nextState.search);
  };

  const runSearch = async (page: number, pageSize = tableState.page_size) => {
    setIsSearching(true);
    setErrorText("");
    try {
      const response = await serverState.search_schedules({
        search: searchText,
        page,
        page_size: pageSize,
      });
      if (response.passthrough) {
        applyTableState(response.passthrough);
      }
    } catch (error) {
      setErrorText(error instanceof Error ? error.message : "Search failed");
    } finally {
      setIsSearching(false);
    }
  };

  const uploadCsv = async () => {
    if (!selectedFile) {
      return;
    }

    setIsUploading(true);
    setStatusText("");
    setErrorText("");
    try {
      const response = await serverState.import_street_schedules({
        requestBody: {
          file: selectedFile,
        },
      });
      applyTableState(response.sideeffect);
      setSelectedFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setStatusText(
        `Imported ${response.passthrough?.imported_count ?? response.sideeffect.total_count} rows`,
      );
    } catch (error) {
      setErrorText(error instanceof Error ? error.message : "Upload failed");
    } finally {
      setIsUploading(false);
    }
  };

  const runCoordinateLookup = async () => {
    const latitude = Number(latitudeText);
    const longitude = Number(longitudeText);
    if (
      !Number.isFinite(latitude) ||
      !Number.isFinite(longitude) ||
      latitude < -90 ||
      latitude > 90 ||
      longitude < -180 ||
      longitude > 180
    ) {
      setErrorText(
        "Enter a latitude between -90 and 90 and longitude between -180 and 180.",
      );
      return;
    }

    setIsLocating(true);
    setStatusText("");
    setErrorText("");
    try {
      const response = await serverState.find_closest_schedule({
        latitude,
        longitude,
      });
      const result = response.passthrough;
      setLookupResult(result);
      setStatusText(
        result.rows.length
          ? `Closest path: ${result.rows[0].corridor} (${formatMeters(
              result.distance_meters ?? 0,
            )} away)`
          : result.indexed_path_count > 0
            ? `No street path within ${formatMeters(
                result.max_distance_meters,
              )} of this point`
            : "No street rows with line coordinates are indexed",
      );
    } catch (error) {
      setLookupResult(null);
      setErrorText(error instanceof Error ? error.message : "Lookup failed");
    } finally {
      setIsLocating(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 px-6 py-8 text-gray-900">
      <div className="mx-auto max-w-7xl">
        <div className="mb-8 flex flex-col gap-4 border-b border-gray-200 pb-6 md:flex-row md:items-end md:justify-between">
          <div>
            <a
              className="mb-3 inline-flex items-center text-sm font-medium text-gray-600 hover:text-gray-950"
              href={serverState.linkGenerator.homeController({})}
            >
              <svg
                className="mr-2 h-4 w-4"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  d="M10 19l-7-7m0 0l7-7m-7 7h18"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                />
              </svg>
              Home
            </a>
            <h1 className="text-3xl font-semibold tracking-normal">
              Street Schedule Admin
            </h1>
            <a
              className="mt-3 inline-flex items-center text-sm font-medium text-gray-600 hover:text-gray-950"
              href={serverState.linkGenerator.streetScheduleMapController({})}
            >
              Open Map Debug
            </a>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm md:grid-cols-3">
            <div className="border-l border-gray-200 pl-4">
              <div className="text-gray-500">Rows</div>
              <div className="text-xl font-semibold tabular-nums">
                {tableState.total_count.toLocaleString()}
              </div>
            </div>
            <div className="border-l border-gray-200 pl-4">
              <div className="text-gray-500">Page</div>
              <div className="text-xl font-semibold tabular-nums">
                {tableState.page} / {totalPages}
              </div>
            </div>
            <div className="border-l border-gray-200 pl-4">
              <div className="text-gray-500">Showing</div>
              <div className="text-xl font-semibold tabular-nums">
                {firstRow}-{lastRow}
              </div>
            </div>
          </div>
        </div>

        <div className="mb-6 grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(360px,440px)] xl:grid-cols-[minmax(0,1fr)_minmax(360px,440px)_minmax(360px,440px)]">
          <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
            <div className="flex flex-col gap-3 sm:flex-row">
              <div className="relative flex-1">
                <svg
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    d="m21 21-4.35-4.35m1.35-5.65a7 7 0 1 1-14 0 7 7 0 0 1 14 0Z"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                  />
                </svg>
                <input
                  className="h-11 w-full rounded-lg border border-gray-200 pl-10 pr-3 text-sm outline-none transition focus:border-gray-400 focus:ring-2 focus:ring-gray-200"
                  onChange={(event) => setSearchText(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      void runSearch(1);
                    }
                  }}
                  placeholder="Search corridor, limits, weekday, CNN..."
                  type="search"
                  value={searchText}
                />
              </div>
              <button
                className="inline-flex h-11 items-center justify-center rounded-lg bg-gray-950 px-4 text-sm font-medium text-white transition hover:bg-gray-800 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={isSearching}
                onClick={() => void runSearch(1)}
                type="button"
              >
                {isSearching ? "Searching" : "Search"}
              </button>
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
            <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
              <label className="grid gap-1 text-xs font-medium text-gray-600">
                Latitude
                <input
                  className="h-11 rounded-lg border border-gray-200 px-3 text-sm tabular-nums text-gray-900 outline-none transition focus:border-gray-400 focus:ring-2 focus:ring-gray-200"
                  inputMode="decimal"
                  max={90}
                  min={-90}
                  onChange={(event) => setLatitudeText(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      void runCoordinateLookup();
                    }
                  }}
                  placeholder="37.7775"
                  step="any"
                  type="number"
                  value={latitudeText}
                />
              </label>
              <label className="grid gap-1 text-xs font-medium text-gray-600">
                Longitude
                <input
                  className="h-11 rounded-lg border border-gray-200 px-3 text-sm tabular-nums text-gray-900 outline-none transition focus:border-gray-400 focus:ring-2 focus:ring-gray-200"
                  inputMode="decimal"
                  max={180}
                  min={-180}
                  onChange={(event) => setLongitudeText(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      void runCoordinateLookup();
                    }
                  }}
                  placeholder="-122.4163"
                  step="any"
                  type="number"
                  value={longitudeText}
                />
              </label>
              <button
                className="inline-flex h-11 items-center justify-center self-end rounded-lg bg-gray-950 px-4 text-sm font-medium text-white transition hover:bg-gray-800 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={isLocating}
                onClick={() => void runCoordinateLookup()}
                type="button"
              >
                {isLocating ? "Finding" : "Find"}
              </button>
            </div>
          </div>

          <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
            <div className="flex flex-col gap-3 sm:flex-row">
              <button
                className="inline-flex h-11 flex-1 items-center justify-center rounded-lg border border-gray-200 bg-white px-4 text-sm font-medium text-gray-700 transition hover:bg-gray-50"
                onClick={() => fileInputRef.current?.click()}
                type="button"
              >
                <svg
                  className="mr-2 h-4 w-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    d="M12 16V4m0 0 4 4m-4-4-4 4M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                  />
                </svg>
                <span className="truncate">{selectedFileLabel}</span>
              </button>
              <input
                ref={fileInputRef}
                accept=".csv,text/csv"
                className="hidden"
                onChange={(event) => {
                  setSelectedFile(event.target.files?.[0] ?? null);
                }}
                type="file"
              />
              <button
                className="inline-flex h-11 items-center justify-center rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
                disabled={!selectedFile || isUploading}
                onClick={() => void uploadCsv()}
                type="button"
              >
                {isUploading ? "Importing" : "Import"}
              </button>
            </div>
          </div>
        </div>

        {(statusText || errorText) && (
          <div
            className={`mb-6 rounded-lg border px-4 py-3 text-sm ${
              errorText
                ? "border-red-200 bg-red-50 text-red-700"
                : "border-emerald-200 bg-emerald-50 text-emerald-700"
            }`}
          >
            {errorText || statusText}
          </div>
        )}

        {lookupResult && (
          <div className="mb-6 rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
            <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <div className="text-sm font-semibold text-gray-950">
                  Closest Path Match
                </div>
                <div className="mt-1 text-sm text-gray-500">
                  Indexed {lookupResult.indexed_count.toLocaleString()} rows
                  across {lookupResult.indexed_path_count.toLocaleString()} paths
                </div>
              </div>
              {lookupRow && (
                <div className="text-right text-sm text-gray-500">
                  <div>
                    {lookupRows.length.toLocaleString()} side-matched of{" "}
                    {lookupPathRows.length.toLocaleString()}
                  </div>
                  <div className="tabular-nums">CNN {lookupRow.cnn}</div>
                </div>
              )}
            </div>

            {lookupRow ? (
              <div className="grid gap-4 text-sm md:grid-cols-5">
                <div>
                  <div className="text-xs font-medium text-gray-500">
                    Corridor
                  </div>
                  <div className="mt-1 font-medium text-gray-950">
                    {lookupRow.corridor}
                  </div>
                </div>
                <div>
                  <div className="text-xs font-medium text-gray-500">
                    Limits
                  </div>
                  <div className="mt-1 text-gray-900">{lookupRow.limits}</div>
                </div>
                <div>
                  <div className="text-xs font-medium text-gray-500">
                    Relative Side
                  </div>
                  <div className="mt-1 text-gray-900">
                    {lookupResult.relative_direction ?? "On line"}
                  </div>
                </div>
                <div>
                  <div className="text-xs font-medium text-gray-500">
                    Distance
                  </div>
                  <div className="mt-1 text-gray-900">
                    {lookupDistanceLabel ?? `>${lookupMaxDistanceLabel}`}
                  </div>
                </div>
                <div>
                  <div className="text-xs font-medium text-gray-500">
                    Line Coordinates
                  </div>
                  <div className="mt-1 text-gray-900">
                    {lookupRow.line_coordinate_count ?? 0} points
                  </div>
                  {coordinateSample && (
                    <div className="mt-1 text-xs tabular-nums text-gray-500">
                      {coordinateSample}
                    </div>
                  )}
                </div>
                <div className="md:col-span-5">
                  <div className="mb-2 text-xs font-medium text-gray-500">
                    Side-Matched Schedules
                  </div>
                  {lookupRows.length > 0 ? (
                    <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                      {lookupRows.map((row) => (
                        <div
                          key={row.id}
                          className="rounded border border-gray-200 bg-gray-50 px-3 py-2"
                        >
                          <div className="font-medium text-gray-950">
                            {row.full_name}, {row.from_hour}:00-{row.to_hour}:00
                          </div>
                          <div className="mt-1 text-xs text-gray-500">
                            {row.cnn_right_left}
                            {row.block_side ? ` / ${row.block_side}` : ""} /
                            Block {row.block_sweep_id}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-500">
                      No schedules on this path match{" "}
                      {lookupResult.relative_direction ?? "the relative side"}.
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="text-sm text-gray-500">
                {lookupEmptyMessage}
              </div>
            )}
          </div>
        )}

        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200 text-left text-sm">
              <thead className="bg-gray-100 text-xs font-semibold uppercase tracking-normal text-gray-600">
                <tr>
                  <th className="px-4 py-3">Corridor</th>
                  <th className="px-4 py-3">Limits</th>
                  <th className="px-4 py-3">Schedule</th>
                  <th className="px-4 py-3">Hours</th>
                  <th className="px-4 py-3">Weeks</th>
                  <th className="px-4 py-3">Side</th>
                  <th className="px-4 py-3">IDs</th>
                  <th className="px-4 py-3">Coords</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {tableState.rows.map((row) => {
                  const weeks = [
                    row.week1,
                    row.week2,
                    row.week3,
                    row.week4,
                    row.week5,
                  ];

                  return (
                    <tr key={row.id} className="align-top hover:bg-gray-50">
                      <td className="px-4 py-3">
                        <div className="max-w-[220px] font-medium text-gray-950">
                          {row.corridor}
                        </div>
                        <div className="mt-1 text-xs text-gray-500">
                          {row.week_day}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="grid min-w-[260px] gap-1">
                          <div>{row.limit_start || row.limits}</div>
                          {row.limit_end && (
                            <div className="text-gray-500">{row.limit_end}</div>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="min-w-[150px]">{row.full_name}</div>
                        {row.holidays && (
                          <div className="mt-1 text-xs font-medium text-amber-700">
                            Holidays
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3 tabular-nums">
                        {row.from_hour}:00-{row.to_hour}:00
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex min-w-[140px] gap-1">
                          {weeks.map((active, index) => (
                            <span
                              key={weekLabels[index]}
                              className={`inline-flex h-7 w-7 items-center justify-center rounded border text-[11px] font-medium ${
                                active
                                  ? "border-gray-900 bg-gray-900 text-white"
                                  : "border-gray-200 bg-white text-gray-400"
                              }`}
                            >
                              {index + 1}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="min-w-[110px]">
                          <div>{row.cnn_right_left}</div>
                          <div className="text-gray-500">{row.block_side || "-"}</div>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="min-w-[120px] space-y-1 text-xs tabular-nums text-gray-600">
                          <div>CNN {row.cnn}</div>
                          <div>Block {row.block_sweep_id}</div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {row.line_coordinate_count ?? "-"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {tableState.rows.length === 0 && (
            <div className="border-t border-gray-100 px-4 py-12 text-center text-sm text-gray-500">
              No rows found
            </div>
          )}

          <div className="flex flex-col gap-3 border-t border-gray-200 bg-gray-50 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="text-sm text-gray-600">
              {firstRow}-{lastRow} of {tableState.total_count.toLocaleString()}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                className="h-9 rounded-lg border border-gray-200 bg-white px-2 text-sm"
                onChange={(event) => {
                  void runSearch(1, Number(event.target.value));
                }}
                value={tableState.page_size}
              >
                {[25, 50, 100].map((pageSize) => (
                  <option key={pageSize} value={pageSize}>
                    {pageSize}
                  </option>
                ))}
              </select>
              <button
                className="inline-flex h-9 items-center justify-center rounded-lg border border-gray-200 bg-white px-3 text-sm font-medium text-gray-700 transition hover:bg-gray-100 disabled:cursor-not-allowed disabled:opacity-50"
                disabled={tableState.page <= 1 || isSearching}
                onClick={() => void runSearch(tableState.page - 1)}
                type="button"
              >
                <svg
                  className="h-4 w-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    d="m15 18-6-6 6-6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                  />
                </svg>
              </button>
              <button
                className="inline-flex h-9 items-center justify-center rounded-lg border border-gray-200 bg-white px-3 text-sm font-medium text-gray-700 transition hover:bg-gray-100 disabled:cursor-not-allowed disabled:opacity-50"
                disabled={tableState.page >= totalPages || isSearching}
                onClick={() => void runSearch(tableState.page + 1)}
                type="button"
              >
                <svg
                  className="h-4 w-4"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <path
                    d="m9 18 6-6-6-6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                  />
                </svg>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default StreetScheduleAdmin;
