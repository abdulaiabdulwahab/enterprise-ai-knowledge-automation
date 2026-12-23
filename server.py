import os
from mcp.server.fastmcp import FastMCP
import core

m = FastMCP('Employee desk')
user = os.environ['DESK_ACTOR']

@m.tool()
def get_employee() -> dict:
    """Read the current employee's equipment age and balance."""
    with core.db() as c:
        return core.profile(user,c)

@m.tool()
def check_leave_balance() -> int:
    """Return unreserved days."""
    return get_employee()['available_days']

@m.tool()
def get_request_status() -> list[dict]:
    """List authorized records."""
    return core.rows(user)

@m.tool()
def search_policy(question:str) -> str:
    """Search the small local policy set by keyword."""
    return core.lookup(question)

@m.tool()
def create_ticket(question:str) -> dict:
    """Prepare an IT ticket for confirmation."""
    return core.draft(user,'ticket',question)

@m.tool()
def submit_leave_request(question:str) -> dict:
    """Prepare leave for confirmation."""
    return core.draft(user,'leave',question)

@m.tool()
def replace_device(question:str) -> dict:
    """Prepare an equipment request for confirmation."""
    return core.draft(user,'equipment',question)

if __name__=='__main__':
    m.run()
