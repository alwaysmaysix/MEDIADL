from __future__ import annotations

import asyncio

from core import events

from .base import BaseDownloader, DownloadContext, DownloadResult


class TorrentAdapter(BaseDownloader):
    engine = "torrent"
    title = "Downloading Torrent"

    async def run(self, context: DownloadContext) -> DownloadResult:
        try:
            import libtorrent as lt
        except Exception:
            return await self.failed(context, "libtorrent is not installed.")

        await self.started(context)
        session = lt.session(
            {
                "listen_interfaces": "0.0.0.0:6881",
                "enable_dht": True,
                "enable_lsd": True,
                "enable_upnp": True,
                "enable_natpmp": True,
                "connections_limit": 2000,
            }
        )
        params = lt.parse_magnet_uri(context.url)
        params.save_path = str(context.dest)
        handle = session.add_torrent(params)

        while not handle.status().has_metadata:
            await asyncio.sleep(0.25)

        name = handle.status().name
        await self.emit(events.file_started(context.task_id, index=context.file_index, total=context.total_files, filename=name))
        while not handle.status().is_seeding:
            status = handle.status()
            downloaded = int(status.total_done)
            total = int(status.total_wanted)
            speed = float(status.download_rate)
            eta = (total - downloaded) / speed if speed else None
            await self.emit(
                events.progress(
                    context.task_id,
                    downloaded_bytes=downloaded,
                    total_bytes=total,
                    eta=eta,
                    details={"peers": status.num_peers, "seeds": status.num_seeds, "availability": f"{status.distributed_copies:.2f}"},
                )
            )
            await self.emit(events.speed(context.task_id, speed=speed))
            if status.progress >= 1:
                break
            await asyncio.sleep(2)

        session.remove_torrent(handle)
        await self.emit(events.file_completed(context.task_id))
        return await self.completed(context, f"Torrent {name} downloaded")
