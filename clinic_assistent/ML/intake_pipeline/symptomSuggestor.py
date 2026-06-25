
import re
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo.errors import OperationFailure
TOP_N = 5


async def ensure_indexes(collection: AsyncIOMotorCollection):
    try:
        await collection.create_index(
            [("name", 1)],
            name="name_prefix_idx",
            collation={"locale": "en", "strength": 2}
        )
    except Exception:
        pass

    try:
        await collection.create_index(
            [("name", "text"), ("synonyms", "text")],
            name="name_synonyms_text_idx",
            weights={"name": 10, "synonyms": 3}
        )
    except Exception:
        pass


async def suggest_symptoms(
    collection: AsyncIOMotorCollection,
    query: str
) -> list[str]:
    await ensure_indexes(collection)

    results: list[str] = []
    seen:    set[str]  = set()

    safe_query   = re.escape(query.strip())
    prefix_regex = {"$regex": f"^{safe_query}", "$options": "i"}

    async for doc in collection.find(
        {"name": prefix_regex},
        {"name": 1, "_id": 0}
    ).limit(TOP_N):
        _collect(doc, results, seen)

    if len(results) >= TOP_N:
        return _format(results)

    async for doc in collection.find(
        {
            "synonyms": {"$elemMatch": prefix_regex},
            "name":     {"$nin": list(seen)}
        },
        {"name": 1, "_id": 0}
    ).limit(TOP_N - len(results)):
        _collect(doc, results, seen)

    if len(results) >= TOP_N:
        return _format(results)

    try:
        async for doc in collection.find(
            {
                "$text": {"$search": query.strip()},
                "name":  {"$nin": list(seen)}
            },
            {"name": 1, "score": {"$meta": "textScore"}, "_id": 0}
        ).sort(
            [("score", {"$meta": "textScore"})]
        ).limit(TOP_N - len(results)):
            _collect(doc, results, seen)
    except OperationFailure:
        pass

    return _format(results)

def _collect(doc: dict, results: list[str], seen: set[str]):
    name = doc.get("name", "").strip()
    if name and name.lower() not in seen:
        seen.add(name.lower())
        results.append(name)


def _format(names: list[str]) -> list[str]:
    return [n.title() for n in names[:TOP_N]]