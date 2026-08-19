from logging import Logger
from typing import List

from fastapi import Request
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo.errors import BulkWriteError

from app.models.tag import SystemTag, UserTag


class TagService:

    def __init__(
            self,
            logger: Logger,
            tag_collection: AsyncIOMotorCollection,
            file_collection: AsyncIOMotorCollection,
    ):
        self.logger = logger
        self.tag_collection = tag_collection
        self.file_collection = file_collection

    async def _insert_tags(self, tags: List[str]) -> List[str]:
        MONGODB_DUPLICATE_KEY_ERROR_CODE = 11000

        try:
            res = await self.tag_collection.insert_many(tags, ordered=False)
            return [str(id_) for id_ in res.inserted_ids]
        except BulkWriteError as e:
            write_errors = e.details.get("writeErrors", [])
            for error in write_errors:
                if error.get("code") != MONGODB_DUPLICATE_KEY_ERROR_CODE:
                    raise e

            failed_ids = {error.get("op", {}).get("_id") for error in write_errors}
            inserted_ids = [str(t["_id"]) for t in tags if t["_id"] not in failed_ids]

            return inserted_ids

    async def _increment_tags_count(self, tags: List[str]) -> None:
        """
        Erhöht den Reference Count für eine Liste von Tags um 1.
        """
        if not tags:
            return

        # Erhöht das Feld 'count' atomar um 1 für alle passenden Tag-IDs
        await self.tag_collection.update_many(
            {"_id": {"$in": tags}}, {"$inc": {"count": 1}}
        )

    async def _decrement_tags_count(self, tags: List[str]) -> None:
        """
        Verringert den Reference Count für eine Liste von Tags um 1.
        """
        if not tags:
            return

        # Verringert das Feld 'count' atomar um 1
        await self.tag_collection.update_many(
            {"_id": {"$in": tags}}, {"$inc": {"count": -1}}
        )

    async def setup_system_tags(self) -> None:
        """
        Fügt eine Liste von System-Tags hocheffizient (Bulk Insert) hinzu.
        Bereits existierende Tags werden dank ordered=False einfach übersprungen.
        """

        system_tags = [
            "marketing",
            "budget",
            "email",
            "form",
            "invoice",
            "letter",
            "memo",
            "news",
            "presentation",
            "survey",
            "resume",
            "research_paper",
            "report",
            "specification",
            "documentation",
            "contract",
            "receipt",
        ]

        to_insert = [SystemTag(id=tag).model_dump(by_alias=True) for tag in system_tags]
        await self._insert_tags(to_insert)

    async def add_tags(self, tags: List[str]) -> List[str]:
        """
        Fügt eine Liste von User-Tags hinzu, verknüpft mit der user_id.
        """
        if not tags:
            return []

        to_insert = [UserTag(id=tag).model_dump(by_alias=True) for tag in tags]

        await self._insert_tags(to_insert)
        await self._increment_tags_count(tags)

        return tags

    async def remove_tags(self, tags: List[str]) -> None:
        """
        Entfernt eine Liste von Tags aus der DB, sofern:
        1. Es sich um löschbare User-Tags handelt.
        2. Die Tags von keiner Datei mehr im 'tags'-Array referenziert werden.
        """
        if not tags:
            return

        await self._decrement_tags_count(tags)

        query = {
            "_id": {"$in": tags},
            "deletable": {"$ne": False},
            "type": {"$ne": "system"},
        }

        tags_in_db = await self.tag_collection.find(query).to_list(length=len(tags))

        for tag in tags_in_db:
            name = tag["_id"]

            in_use_count = await self.file_collection.count_documents({"tags": name})
            if in_use_count > 0:
                continue

            await self.tag_collection.delete_one({"_id": name})

    async def get_all_tags(self) -> str:
        """
        Gibt alle Tags aus der Datenbank heraus.
        """
        cursor = self.tag_collection.find({"type": "system"}, {"_id": 1})
        tag_list = [tag["_id"] async for tag in cursor]
        return ", ".join(tag_list)

    async def get_tags_count(self) -> int:
        """
        Gibt die Gesamtzahl aller gespeicherten Tags zurück.
        """
        return await self.tag_collection.count_documents({})


def get_tag_service(request: Request) -> TagService:
    return request.app.state.tag_service
