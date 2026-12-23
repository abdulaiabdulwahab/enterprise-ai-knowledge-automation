import json
import os,sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def call(user,name,q):
    params=StdioServerParameters(command=sys.executable,args=['server.py'],
        env={'DESK_ACTOR':user,'LAB_DATA':os.getenv('LAB_DATA','data')})
    async with stdio_client(params) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            await session.initialize()
            if name not in {t.name for t in (await session.list_tools()).tools}:
                raise RuntimeError('Tool missing')
            result=await session.call_tool(name,{'question':q})
    if result.isError:
        raise ValueError('Check device age, leave balance and day count')
    return json.loads(result.content[0].text)
