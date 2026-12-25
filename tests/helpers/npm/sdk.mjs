// The MCP SDK reduced to a list of the registered tools
export const tools = new Map();

export class McpServer {
  tool(name, description, schema, run) { tools.set(name, { description, schema, run }); }
  async connect() {}
}
export class StdioServerTransport {}
