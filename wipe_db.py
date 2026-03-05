import asyncio
from core.graph.odin_graph.client import SGGClient

async def wipe():
    client = SGGClient("bolt://localhost:7687", "neo4j", "odin_secret")
    await client.connect()
    async with client._driver.session() as s:
        await s.run("MATCH (n) DETACH DELETE n;")
    await client.close()
    print("Graph wiped!")

asyncio.run(wipe())
