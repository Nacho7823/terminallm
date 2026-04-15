- hacer que no se pueda escribir arriba de assistant

- agregar tests

- agregar soporte streaming

- hacer /mcp add interactivo (agregar primero nombre, enter, local/remoto, enter, url / comando, ...)

- revisar tools(creo que no andan)

- creo que las configuraciones se aplican cuando se reinicia

- hacer mas interactivos los comandos /tools, el usuario no sabe que argumentos lleva ni nada:
 /tools
Available Tools:

  create_entities (memory)
    Create multiple new entities in the knowledge grap...
  create_relations (memory)
    Create multiple new relations between entities in ...
  add_observations (memory)
    Add new observations to existing entities in the k...
  delete_entities (memory)
    Delete multiple entities and their associated rela...
  delete_observations (memory)
    Delete specific observations from entities in the ...
  delete_relations (memory)
    Delete multiple relations from the knowledge graph
  read_graph (memory)
    Read the entire knowledge graph
  search_nodes (memory)
    Search for nodes in the knowledge graph based on a...
  open_nodes (memory)
    Open specific nodes in the knowledge graph by thei...

Use /tools run <name> <args-json> to execute
> /tools run 
Usage: /tools run <name> 
> /tools run create_entities
Result from create_entities:
MCP error -32602: Input validation error: Invalid arguments for tool create_entities: [
  {
    "expected": "array",
    "code": "invalid_type",
    "path": [
      "entities"
    ],
    "message": "Invalid input: expected array, received undefined"
  }
]
> /tools run create_entities hola
Invalid JSON in arguments
> 



- agrega alguna forma para detener la generacion
