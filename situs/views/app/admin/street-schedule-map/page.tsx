import React, { useEffect, useMemo, useRef, useState } from "react";
import type {
  StreetScheduleMapData,
  StreetScheduleMapPath,
} from "../../../_server/controllers";
import { useServer } from "./_server/useServer";

const TILE_SIZE = 256;
const MIN_ZOOM = 11;
const MAX_ZOOM = 18;
const DEFAULT_CENTER = { latitude: 37.7749, longitude: -122.4194 };
const DEFAULT_ZOOM = 13;

type Point = {
  x: number;
  y: number;
};

type Viewport = {
  latitude: number;
  longitude: number;
  zoom: number;
};

type Dimensions = {
  width: number;
  height: number;
};

type DragState = {
  pointerId: number;
  startX: number;
  startY: number;
  centerPixel: Point;
};

const clamp = (value: number, min: number, max: number) =>
  Math.min(Math.max(value, min), max);

const worldSize = (zoom: number) => TILE_SIZE * 2 ** zoom;

const project = (
  latitude: number,
  longitude: number,
  zoom: number,
): Point => {
  const sinLatitude = Math.sin((latitude * Math.PI) / 180);
  const size = worldSize(zoom);
  return {
    x: ((longitude + 180) / 360) * size,
    y:
      (0.5 -
        Math.log((1 + sinLatitude) / (1 - sinLatitude)) / (4 * Math.PI)) *
      size,
  };
};

const unproject = (x: number, y: number, zoom: number) => {
  const size = worldSize(zoom);
  const longitude = (x / size) * 360 - 180;
  const latitude =
    (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / size))) * 180) / Math.PI;
  return { latitude, longitude };
};

const normalizeTileX = (tileX: number, zoom: number) => {
  const tileCount = 2 ** zoom;
  return ((tileX % tileCount) + tileCount) % tileCount;
};

const coordinatesToPoints = (
  lineCoordinates: number[],
  viewport: Viewport,
  dimensions: Dimensions,
) => {
  const center = project(viewport.latitude, viewport.longitude, viewport.zoom);
  const topLeft = {
    x: center.x - dimensions.width / 2,
    y: center.y - dimensions.height / 2,
  };
  const points: string[] = [];

  for (let index = 0; index < lineCoordinates.length; index += 2) {
    const longitude = lineCoordinates[index];
    const latitude = lineCoordinates[index + 1];
    const projected = project(latitude, longitude, viewport.zoom);
    points.push(`${projected.x - topLeft.x},${projected.y - topLeft.y}`);
  }

  return points.join(" ");
};

const useElementDimensions = () => {
  const ref = useRef<HTMLDivElement | null>(null);
  const [dimensions, setDimensions] = useState<Dimensions>({
    width: 0,
    height: 0,
  });

  useEffect(() => {
    const element = ref.current;
    if (!element) {
      return;
    }

    const updateDimensions = () => {
      setDimensions({
        width: element.clientWidth,
        height: element.clientHeight,
      });
    };
    updateDimensions();

    const observer = new ResizeObserver(updateDimensions);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return { ref, dimensions };
};

const StreetScheduleMap = () => {
  const serverState = useServer();
  const { ref: mapRef, dimensions } = useElementDimensions();
  const [mapData, setMapData] = useState<StreetScheduleMapData | null>(null);
  const [selectedPath, setSelectedPath] =
    useState<StreetScheduleMapPath | null>(null);
  const [searchText, setSearchText] = useState("");
  const [statusText, setStatusText] = useState("Loading map paths...");
  const [errorText, setErrorText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [hasFitInitialData, setHasFitInitialData] = useState(false);
  const [dragState, setDragState] = useState<DragState | null>(null);
  const [viewport, setViewport] = useState<Viewport>({
    ...DEFAULT_CENTER,
    zoom: DEFAULT_ZOOM,
  });

  const boundsAvailable =
    mapData?.min_latitude != null &&
    mapData?.min_longitude != null &&
    mapData?.max_latitude != null &&
    mapData?.max_longitude != null;

  const fitToData = (data = mapData) => {
    if (
      !data ||
      data.min_latitude == null ||
      data.min_longitude == null ||
      data.max_latitude == null ||
      data.max_longitude == null ||
      dimensions.width <= 0 ||
      dimensions.height <= 0
    ) {
      return;
    }

    const centerLatitude = (data.min_latitude + data.max_latitude) / 2;
    const centerLongitude = (data.min_longitude + data.max_longitude) / 2;
    const minPoint = project(data.max_latitude, data.min_longitude, 0);
    const maxPoint = project(data.min_latitude, data.max_longitude, 0);
    const padding = 72;
    const availableWidth = Math.max(dimensions.width - padding * 2, 1);
    const availableHeight = Math.max(dimensions.height - padding * 2, 1);
    const zoomX = Math.log2(availableWidth / Math.max(maxPoint.x - minPoint.x, 1));
    const zoomY = Math.log2(availableHeight / Math.max(maxPoint.y - minPoint.y, 1));
    const zoom = clamp(Math.floor(Math.min(zoomX, zoomY)), MIN_ZOOM, MAX_ZOOM);

    setViewport({
      latitude: centerLatitude,
      longitude: centerLongitude,
      zoom,
    });
  };

  const loadPaths = async (search = searchText) => {
    setIsLoading(true);
    setErrorText("");
    setStatusText("Loading map paths...");
    try {
      const response = await serverState.load_map_paths({
        search,
        limit: 15000,
      });
      const nextData = response.passthrough;
      setMapData(nextData);
      setSelectedPath(nextData.paths[0] ?? null);
      setStatusText(
        `Loaded ${nextData.paths.length.toLocaleString()} paths from ${nextData.total_records.toLocaleString()} records`,
      );
      fitToData(nextData);
      if (!hasFitInitialData) {
        setHasFitInitialData(true);
      }
    } catch (error) {
      setErrorText(error instanceof Error ? error.message : "Map load failed");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadPaths("");
  }, []);

  useEffect(() => {
    if (!hasFitInitialData || !mapData || dimensions.width <= 0) {
      return;
    }
    fitToData(mapData);
  }, [hasFitInitialData, dimensions.width, dimensions.height]);

  const centerPixel = useMemo(
    () => project(viewport.latitude, viewport.longitude, viewport.zoom),
    [viewport],
  );
  const topLeft = {
    x: centerPixel.x - dimensions.width / 2,
    y: centerPixel.y - dimensions.height / 2,
  };
  const tileCount = 2 ** viewport.zoom;
  const tiles = [];
  const startTileX = Math.floor(topLeft.x / TILE_SIZE);
  const endTileX = Math.ceil((topLeft.x + dimensions.width) / TILE_SIZE);
  const startTileY = Math.max(0, Math.floor(topLeft.y / TILE_SIZE));
  const endTileY = Math.min(
    tileCount - 1,
    Math.ceil((topLeft.y + dimensions.height) / TILE_SIZE),
  );

  for (let tileX = startTileX; tileX <= endTileX; tileX += 1) {
    for (let tileY = startTileY; tileY <= endTileY; tileY += 1) {
      tiles.push({
        key: `${tileX}:${tileY}:${viewport.zoom}`,
        x: tileX,
        y: tileY,
        wrappedX: normalizeTileX(tileX, viewport.zoom),
        left: tileX * TILE_SIZE - topLeft.x,
        top: tileY * TILE_SIZE - topLeft.y,
      });
    }
  }

  const zoomBy = (delta: number) => {
    setViewport((current) => ({
      ...current,
      zoom: clamp(current.zoom + delta, MIN_ZOOM, MAX_ZOOM),
    }));
  };

  const handlePointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragState({
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      centerPixel,
    });
  };

  const handlePointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!dragState || dragState.pointerId !== event.pointerId) {
      return;
    }

    const nextCenter = unproject(
      dragState.centerPixel.x - (event.clientX - dragState.startX),
      dragState.centerPixel.y - (event.clientY - dragState.startY),
      viewport.zoom,
    );
    setViewport((current) => ({
      ...current,
      latitude: nextCenter.latitude,
      longitude: nextCenter.longitude,
    }));
  };

  const handleWheel = (event: React.WheelEvent<HTMLDivElement>) => {
    event.preventDefault();
    zoomBy(event.deltaY < 0 ? 1 : -1);
  };

  const selectedPathPoints =
    selectedPath && dimensions.width > 0
      ? coordinatesToPoints(selectedPath.line_coordinates, viewport, dimensions)
      : "";

  return (
    <div className="min-h-screen bg-gray-50 text-gray-900">
      <div className="border-b border-gray-200 bg-white px-6 py-4">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 md:flex-row md:items-end md:justify-between">
          <div>
            <a
              className="mb-2 inline-flex items-center text-sm font-medium text-gray-600 hover:text-gray-950"
              href={serverState.linkGenerator.streetScheduleAdminController({})}
            >
              Street Schedule Admin
            </a>
            <h1 className="text-2xl font-semibold tracking-normal">
              Street Schedule Map Debug
            </h1>
          </div>
          <div className="flex flex-wrap gap-2 text-sm">
            <button
              className="inline-flex h-9 items-center rounded-lg border border-gray-200 bg-white px-3 font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
              disabled={!boundsAvailable}
              onClick={() => fitToData()}
              type="button"
            >
              Fit
            </button>
            <button
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-gray-200 bg-white font-medium text-gray-700 hover:bg-gray-50"
              onClick={() => zoomBy(-1)}
              type="button"
            >
              -
            </button>
            <button
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-gray-200 bg-white font-medium text-gray-700 hover:bg-gray-50"
              onClick={() => zoomBy(1)}
              type="button"
            >
              +
            </button>
          </div>
        </div>
      </div>

      <div className="mx-auto grid h-[calc(100vh-89px)] max-w-7xl lg:grid-cols-[340px_minmax(0,1fr)]">
        <aside className="overflow-y-auto border-r border-gray-200 bg-white p-4">
          <div className="mb-4 grid gap-2">
            <label className="text-xs font-medium text-gray-600">
              Search
              <input
                className="mt-1 h-10 w-full rounded-lg border border-gray-200 px-3 text-sm outline-none transition focus:border-gray-400 focus:ring-2 focus:ring-gray-200"
                onChange={(event) => setSearchText(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    void loadPaths();
                  }
                }}
                placeholder="Corridor, limits, CNN..."
                type="search"
                value={searchText}
              />
            </label>
            <button
              className="inline-flex h-10 items-center justify-center rounded-lg bg-gray-950 px-3 text-sm font-medium text-white hover:bg-gray-800 disabled:opacity-60"
              disabled={isLoading}
              onClick={() => void loadPaths()}
              type="button"
            >
              {isLoading ? "Loading" : "Load Paths"}
            </button>
          </div>

          {(statusText || errorText) && (
            <div
              className={`mb-4 rounded-lg border px-3 py-2 text-sm ${
                errorText
                  ? "border-red-200 bg-red-50 text-red-700"
                  : "border-emerald-200 bg-emerald-50 text-emerald-700"
              }`}
            >
              {errorText || statusText}
            </div>
          )}

          {mapData && (
            <div className="mb-4 grid grid-cols-2 gap-3 text-sm">
              <div className="border-l border-gray-200 pl-3">
                <div className="text-gray-500">Paths</div>
                <div className="text-lg font-semibold tabular-nums">
                  {mapData.paths.length.toLocaleString()}
                </div>
              </div>
              <div className="border-l border-gray-200 pl-3">
                <div className="text-gray-500">Records</div>
                <div className="text-lg font-semibold tabular-nums">
                  {mapData.total_records.toLocaleString()}
                </div>
              </div>
            </div>
          )}

          {selectedPath && (
            <div className="border-t border-gray-200 pt-4 text-sm">
              <div className="text-xs font-medium uppercase text-gray-500">
                Selected Path
              </div>
              <div className="mt-2 font-semibold text-gray-950">
                {selectedPath.corridor}
              </div>
              <div className="mt-1 text-gray-700">{selectedPath.limits}</div>
              <div className="mt-3 grid gap-2 text-gray-600">
                <div>CNN {selectedPath.cnn}</div>
                <div>{selectedPath.line_coordinate_count} points</div>
                <div>{selectedPath.schedule_count} schedule rows</div>
                <div>
                  {selectedPath.block_sides.length
                    ? selectedPath.block_sides.join(", ")
                    : "No block side"}
                </div>
              </div>
            </div>
          )}
        </aside>

        <main className="relative min-h-[560px] bg-gray-100">
          <div
            ref={mapRef}
            className="absolute inset-0 cursor-grab overflow-hidden active:cursor-grabbing"
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={() => setDragState(null)}
            onWheel={handleWheel}
          >
            {tiles.map((tile) => (
              <img
                key={tile.key}
                alt=""
                className="absolute h-64 w-64 select-none"
                draggable={false}
                src={`https://tile.openstreetmap.org/${viewport.zoom}/${tile.wrappedX}/${tile.y}.png`}
                style={{
                  left: tile.left,
                  top: tile.top,
                }}
              />
            ))}
            <svg
              className="pointer-events-none absolute inset-0"
              height={dimensions.height}
              width={dimensions.width}
            >
              {mapData?.paths.map((path) => (
                <polyline
                  key={path.path_id}
                  fill="none"
                  points={coordinatesToPoints(
                    path.line_coordinates,
                    viewport,
                    dimensions,
                  )}
                  stroke="#2563eb"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeOpacity={selectedPath?.path_id === path.path_id ? 0.95 : 0.4}
                  strokeWidth={selectedPath?.path_id === path.path_id ? 4 : 2}
                />
              ))}
              {selectedPathPoints && (
                <polyline
                  fill="none"
                  points={selectedPathPoints}
                  stroke="#f97316"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeOpacity={1}
                  strokeWidth={6}
                />
              )}
            </svg>
            <svg
              className="absolute inset-0"
              height={dimensions.height}
              width={dimensions.width}
            >
              {mapData?.paths.map((path) => (
                <polyline
                  key={path.path_id}
                  className="cursor-pointer"
                  fill="none"
                  onClick={(event) => {
                    event.stopPropagation();
                    setSelectedPath(path);
                  }}
                  points={coordinatesToPoints(
                    path.line_coordinates,
                    viewport,
                    dimensions,
                  )}
                  stroke="transparent"
                  strokeLinecap="round"
                  strokeWidth={10}
                />
              ))}
            </svg>
            <div className="absolute bottom-3 right-3 rounded bg-white/90 px-2 py-1 text-xs text-gray-700 shadow-sm">
              Map data (c) OpenStreetMap contributors
            </div>
            <div className="absolute left-3 top-3 rounded bg-white/90 px-2 py-1 text-xs tabular-nums text-gray-700 shadow-sm">
              {viewport.latitude.toFixed(5)}, {viewport.longitude.toFixed(5)} / z
              {viewport.zoom}
            </div>
          </div>
        </main>
      </div>
    </div>
  );
};

export default StreetScheduleMap;
