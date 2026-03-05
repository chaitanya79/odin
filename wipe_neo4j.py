import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "core/runtime"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "core/graph"))

from odin_graph.client import SGGClient

async def wipe():
    client = SGGClient("bolt://localhost:7687", "neo4j", "odin_secret")
    await client.connect()
    async with client._driver.session() as s:
        await s.run("MATCH (n) DETACH DELETE n;")
    await client.close()
    print("Neo4j database successfully wiped clean.")

if __name__ == "__main__":
    asyncio.run(wipe())
