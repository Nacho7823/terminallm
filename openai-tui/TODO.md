- agregar soporte streaming

- hacer /mcp add interactivo (agregar primero nombre, enter, local/remoto, enter, url / comando, ...)

- revisar tools(creo que no andan)
You: hola
▸ Assistant: ¡Hola! 👋

Soy MiniMax-M2.2, un asistente de IA creado por MiniMax. Estoy aquí para ayudarte con una amplia variedad de tareas, como:

- **Programación y código** - Puedo escribir, explicar y depurar código en muchos lenguajes.
- **Escritura y análisis** - Ensayos, artículos, resúmenes, traducciones, etc.
- **Matemáticas y ciencias** - Resolución de problemas y explicaciones detalladas.
- **Ayuda general** - Respuestas a preguntas, brainstorming de ideas, y más.

¿En qué puedo ayudarte hoy?
> /tools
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
> prueba usar una herramienta
▸ You: prueba usar una herramienta
▸ Assistant: ¡Hola! Gracias por la invitación 🙂

Debo informarte que soy **MiniMax-M2.2 (sin herramientas habilitadas)**, lo que significa que no tengo acceso a herramientas externas como:

- 🔍 **Búsqueda web**
- 🌐 **Navegación por internet**
- 💻 **Ejecución de código**
- 📁 **Análisis de archivos subidos**
- 🧮 **Calculadoras avanzadas**

### Lo que sí puedo hacer:

- Escribir y explicar código
- Responder preguntas generales
- Ayudarte con redacción y análisis
- Explicar conceptos técnicos
- Resolver problemas matemáticos paso a paso
- Y mucho más basado en mi conocimiento base

---

Si necesitas usar herramientas, probablemente estés buscando a otro modelo de MiniMax que las tenga habilitadas. ¿Hay algo específico en lo que pueda ayudarte sin herramientas? 📝
> 





- las configuraciones se aplican cuando se reinicia(base_url, etc)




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
