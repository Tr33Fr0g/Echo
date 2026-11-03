todos = []
todos.append({"task": "buy kneepads", "done": False})
todos.append({"task": "Finish my devlog", "done": False})
print(todos)
print(todos[0]["task"])
todos[1]["done"] = True
print(todos[1])