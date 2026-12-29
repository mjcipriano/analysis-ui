"""Entry point of the frozen ``analysis-ui-mcp`` console program (see analysis-ui.spec): the MCP server that
Claude Desktop starts. It writes nothing but the protocol to stdout."""
from analysis_ui.desktop import restore_library_env
from analysis_ui.mcp_server import main

if __name__ == "__main__":
    restore_library_env()          # programs started from here (the application) get the user's library path
    main()
