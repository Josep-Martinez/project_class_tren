"""Run one Renfe GTFS-RT capture and print its quality summary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .gtfs_static import GTFSTripResolver, download_static_gtfs
from .renfe_gtfs_rt import DEFAULT_FEED_URL, fetch_and_capture
from ..track_network.valencian_corridor import ValencianCorridor, extract_geojson_context


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_FEED_URL, help="GTFS-RT JSON URL")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw/trains"))
    parser.add_argument(
        "--processed-dir", type=Path, default=Path("data/processed/trains")
    )
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument(
        "--gtfs-zip",
        type=Path,
        default=Path("data/raw/gtfs/renfe_av_ld_md_gtfs.zip"),
        help="Local Renfe static GTFS ZIP",
    )
    parser.add_argument(
        "--download-static-gtfs",
        action="store_true",
        help="Download and archive the official Renfe static GTFS before capture",
    )
    parser.add_argument(
        "--corridor-csv",
        type=Path,
        help="Optional user-supplied Valencia 10 m geometry CSV",
    )
    parser.add_argument(
        "--context-geojson",
        type=Path,
        help="Optional rail-line GeoJSON to crop for Valencia map context",
    )
    parser.add_argument("--corridor-radius-m", type=float, default=250)
    args = parser.parse_args()

    if args.context_geojson and not args.corridor_csv:
        parser.error("--context-geojson requiere --corridor-csv")

    gtfs_path = None
    if args.download_static_gtfs:
        static_download = download_static_gtfs(timeout_seconds=args.timeout)
        gtfs_path = static_download.path
    elif args.gtfs_zip.is_file():
        gtfs_path = args.gtfs_zip
    resolver = GTFSTripResolver.from_zip(gtfs_path) if gtfs_path else None
    corridor = ValencianCorridor.from_csv(args.corridor_csv) if args.corridor_csv else None

    result = fetch_and_capture(
        output_dir=args.raw_dir,
        processed_dir=args.processed_dir,
        source_url=args.url,
        timeout_seconds=args.timeout,
        gtfs_resolver=resolver,
        gtfs_static_ref=str(gtfs_path) if gtfs_path else None,
        corridor_enricher=corridor,
        corridor_proximity_radius_m=args.corridor_radius_m,
    )
    corridor_path = None
    if corridor:
        corridor_path = (
            args.processed_dir.parent
            / "tracks"
            / f"valencian_centerline_{corridor.source_sha256[:12]}.geojson"
        )
        corridor_path.parent.mkdir(parents=True, exist_ok=True)
        if not corridor_path.exists():
            with corridor_path.open("x", encoding="utf-8") as stream:
                json.dump(corridor.to_geojson(), stream, ensure_ascii=False, indent=2)
                stream.write("\n")
    context_path = None
    context_metadata = None
    if args.context_geojson and corridor:
        context = extract_geojson_context(args.context_geojson, corridor)
        context_metadata = context["metadata"]
        context_path = (
            args.processed_dir.parent
            / "tracks"
            / (
                "valencian_context_"
                f"{corridor.source_sha256[:10]}_"
                f"{context_metadata['source_sha256'][:10]}.geojson"
            )
        )
        context_path.parent.mkdir(parents=True, exist_ok=True)
        if not context_path.exists():
            with context_path.open("x", encoding="utf-8") as stream:
                json.dump(context, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
    print(
        json.dumps(
            {
                "capture_status": "captured",
                "raw_snapshot": str(result.raw_path),
                "metadata": str(result.metadata_path),
                "normalized": str(result.normalized_path),
                "static_gtfs": str(gtfs_path) if gtfs_path else None,
                "corridor_csv": str(args.corridor_csv) if args.corridor_csv else None,
                "corridor_geometry": str(corridor_path) if corridor_path else None,
                "context_geojson": str(context_path) if context_path else None,
                "context_metadata": context_metadata,
                "inspection": result.inspection,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
