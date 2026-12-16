import ollama
todo = []
def add_todo(task: str):
    """Add a task to Bryan's to-do list.
        
        Args: 
            task: The task to add, for example 'buy kneepads'
    """
    todo.append(task)
    return "Added"

user_text = input("You: ")

messages = [{"role": "user", "content": user_text}]

response = ollama.chat(
                    model="qwen3.5:9b",
                    messages=messages,
                    think=False,
                    stream=False,
                    tools=[add_todo]
                    )
messages.append(response.message)
print(response.message.tool_calls)

if response.message.tool_calls != None:
    for call in response.message.tool_calls:
        result = add_todo(call.function.arguments["task"])
        messages.append({"role":"tool", "content": result, "tool_name": call.function.name})
    final = ollama.chat(
        model="qwen3.5:9b",
        messages=messages,
        think=False,
        stream=False,
        tools=[add_todo]    
        )
    print(final.message.content)
print(todo)