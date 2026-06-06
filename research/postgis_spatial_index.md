# PostGIS Spatial Index Algorithm

PostGIS spatial indexes are usually PostgreSQL `GiST` indexes over a
`geometry` or `geography` column. Conceptually, the default GiST spatial index
behaves like an R-tree: it stores simplified bounding boxes for spatial values
and organizes those boxes hierarchically.

For a point column, each indexed entry is a tiny bounding box around that point.
For lines or polygons, the indexed entry is the geometry's bounding box. During
search, Postgres first traverses the tree to find bounding boxes that could
match the query area. It then runs the exact spatial calculation only on those
candidate rows. This two-phase design is why spatial indexes work well for
large tables: the index cheaply eliminates most rows before expensive geospatial
math is performed.

For latitude/longitude search, the usual pattern is:

1. Store coordinates as a PostGIS point, often `geography(Point, 4326)` for
   global longitude/latitude data or `geometry(Point, 4326)` for local/projected
   data.
2. Create a GiST index on that spatial point column.
3. Query with index-aware spatial functions such as `ST_DWithin`,
   `ST_Intersects`, `ST_Contains`, or nearest-neighbor distance operators.

Using `ST_DWithin(point_column, query_point, radius)` is preferable to
`ST_Distance(point_column, query_point) < radius` because `ST_DWithin` can use
the spatial index as a bounding-box prefilter. `ST_Distance` alone generally has
to compute a distance against every row.

Sources:

- PostGIS spatial index FAQ: https://postgis.net/documentation/faq/spatial-indexes/
- PostGIS spatial indexing workshop: https://postgis.net/workshops/postgis-intro/indexing.html
- PostGIS spatial query docs: https://postgis.net/docs/manual-3.2/using_postgis_query.html
- PostGIS geography guidance: https://www.postgis.net/docs/using_postgis_dbmanagement.html
