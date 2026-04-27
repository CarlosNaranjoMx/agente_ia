import os
import json

class Agent:
    def __init__(self):
        self.setup_tools()
        self.messages = [
            {
                "role": "system",
                "content": "Eres un asistente útil que habla español y eres muy conciso con tus respuestas. Si el usuario te pide realizar una acción con una herramienta, usa la herramienta en lugar de solo explicar cómo hacerlo."
            }
        ]

    def setup_tools(self):
        self.functions = [
            {
                "name": "list_files_in_dir",
                "description": "Lista los archivos que existen en un directorio dado (por defecto es el directorio actual)",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "directory": {
                            "type": "string",
                            "description": "Directorio para listar (opcional). Por defecto es el directorio actual"
                        }
                    },
                    "required": []
                }
            },
            {
                "name": "read_file",
                "description": "Lee el contenido de un archivo en una ruta especificada",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "La ruta del archivo a leer"
                        }
                    },
                    "required": ["path"]
                }
            },
            {
                "name": "edit_file",
                "description": "Edita el contenido de un archivo reemplazando prev_text por new_text. Crea el archivo si no existe.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "La ruta del archivo a editar"
                        },
                        "prev_text": {
                            "type": "string",
                            "description": "El texto que se va a buscar para reemplazar (puede ser vacío para archivos nuevos)"
                        },
                        "new_text": {
                            "type": "string",
                            "description": "El texto que reemplazará a prev_text (o el texto para un archivo nuevo)"
                        }
                    },
                    "required": ["path", "new_text"]
                }
            }
        ]

    def list_files_in_dir(self, directory="."):
        print("  Herramienta llamada: list_files_in_dir")
        try:
            files = os.listdir(directory)
            return {"files": files}
        except Exception as e:
            return {"error": str(e)}

    def read_file(self, path):
        print("  Herramienta llamada: read_file")
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            err = f"Error al leer el archivo {path}: {e}"
            print(err)
            return {"error": err}

    def edit_file(self, path, prev_text, new_text):
        print("  Herramienta llamada: edit_file")
        try:
            existed = os.path.exists(path)
            if existed and prev_text:
                content = self.read_file(path)
                if isinstance(content, dict) and "error" in content:
                    return content
                if prev_text not in content:
                    return {"error": f"Texto '{prev_text}' no encontrado en el archivo"}
                content = content.replace(prev_text, new_text)
            else:
                dir_name = os.path.dirname(path)
                if dir_name:
                    os.makedirs(dir_name, exist_ok=True)
                content = new_text

            with open(path, "w", encoding="utf-8") as f:
                f.write(content)

            action = "editado" if existed and prev_text else "creado"
            return {"message": f"Archivo {path} {action} exitosamente"}
        except Exception as e:
            err = f"Error al crear o editar el archivo {path}: {e}"
            print(err)
            return {"error": err}

    def process_response(self, response):
        def get_value(obj, attr, default=None):
            if isinstance(obj, dict):
                return obj.get(attr, default)
            return getattr(obj, attr, default)

        def parse_tool_call(message):
            tool_calls = get_value(message, "tool_calls")
            if tool_calls:
                tool_call = tool_calls[0]
                function = get_value(tool_call, "function", {})
                fn_name = get_value(function, "name")
                arguments = get_value(function, "arguments", "{}")
                call_id = get_value(tool_call, "id")
                return fn_name, arguments, call_id

            function_call = get_value(message, "function_call")
            if function_call:
                fn_name = get_value(function_call, "name")
                arguments = get_value(function_call, "arguments", "{}")
                call_id = get_value(function_call, "id")
                return fn_name, arguments, call_id

            return None, None, None

        if not hasattr(response, "choices"):
            print("Respuesta del modelo no reconocida")
            return False

        for choice in response.choices:
            message = get_value(choice, "message")
            if message is None:
                continue

            fn_name, arguments, call_id = parse_tool_call(message)
            if fn_name:
                if isinstance(arguments, str):
                    args = json.loads(arguments)
                else:
                    args = arguments
                if args is None:
                    args = {}

                print(f"  - El modelo considera llamar a la herramienta {fn_name}")
                print(f"  - Argumentos: {args}")

                if fn_name == "list_files_in_dir":
                    result = self.list_files_in_dir(**args)
                elif fn_name == "read_file":
                    result = self.read_file(**args)
                elif fn_name == "edit_file":
                    result = self.edit_file(**args)
                else:
                    result = {"error": f"Herramienta desconocida: {fn_name}"}

                assistant_tool_message = {
                    "role": "assistant",
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": fn_name,
                                "arguments": json.dumps(args, ensure_ascii=False),
                            },
                        }
                    ]
                }
                self.messages.append(assistant_tool_message)

                if fn_name == "list_files_in_dir" and isinstance(result, dict) and "files" in result:
                    tool_text = "Archivos y directorios encontrados:\n" + "\n".join(result["files"])
                else:
                    tool_text = json.dumps(result, ensure_ascii=False)

                self.messages.append({
                    "role": "tool",
                    "tool_call_id": call_id,
                    "content": tool_text,
                })
                return True

            content = get_value(message, "content")
            if content is not None:
                if isinstance(content, str):
                    reply = content
                elif isinstance(content, list):
                    parts = []
                    for part in content:
                        if isinstance(part, str):
                            parts.append(part)
                        elif isinstance(part, dict):
                            parts.append(part.get("text", ""))
                        else:
                            parts.append(get_value(part, "text", str(part)))
                    reply = "\n".join([p for p in parts if p])
                elif isinstance(content, dict):
                    reply = content.get("text", str(content))
                else:
                    reply = str(content)

                print(f"Asistente: {reply}")
                self.messages.append({"role": "assistant", "content": reply})
                return False

        print("Respuesta del modelo no contenía un mensaje válido.")
        return False
