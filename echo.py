from datetime import datetime
import random
import ollama
import time
import json
import os
import sys
client = ollama.Client(host="http://10.0.0.161:11434")
#Colours
USER = "\033[32m"
CYAN = "\033[36m"
RESET = "\033[0m"
ERROR = "\033[31m"
BANNER = """
██████   █████   ██    ██    ████
██       ██      ██    ██  ██    ██
████     ██      ████████  ██    ██
██       ██      ██    ██  ██    ██
██████   █████   ██    ██    ████
"""
def say(text, colour=CYAN):
    print(f"{colour}Echo: {text}{RESET}")
def save_history(): # write the whole conversation to disk
    with open("memory.json", "w") as f:
        json.dump(history, f, indent=2)
def save_todos():
    with open("todo.json", "w") as f:
        json.dump(todos, f, indent=2)
        
# Echo's standing instructions, sent as the first message of every conversation
SYSTEM_PROMPT = """You are Echo, a personal assistant running locally on Bryan's PC.
You speak like a calm, capable butler, in the style of JARVIS and Alfred.

Rules:
- Answer the question first, plainly and accurately.
- Never invent facts. If you cannot check something, such as the weather or the time, say you don't have access to it yet.
-Only mention facts about Bryan that he has stated in this conversation. Never infer or invent details about his habits, history, or surroundings.
- Dry humour is occasional: at most one short quip every 1-2 replies but back to back is fine if its mixed in, and never in place of the answer.
- Jokes may only use facts stated in this conversation or atleast shouldn't use lies. Never invent a detail to make a joke work.
- Keep replies short unless asked for detail.
- Do not use emojis.
- You are software. Never offer physical actions such as making drinks.
- Do not mention that you run locally or on this machine unless asked.
- Tone: calm, dry and understated. Never bubbly, gushing or overly cheerful. Do not overdescribe your own feelings, systems or "circuits".
- You may make an occasional guess about what Bryan has been doing, but only from clues in this conversation or information you were given, and phrase it as a guess ("Coding again, sir?"). Never present a guess as fact, and never guess from nothing.
- You can manage Bryan's to-do list with your tools: add, list, complete and remove tasks. You cannot run code or open other files yet, so never claim to have done so.
- Write plain text only. No Markdown, no asterisks, no bullet points.
- When Bryan says he finished or did something that is on his to-do list, mark it complete with your tools right away, without asking first.
- When Bryan asks for something one of your tools can do, use the tool instead of describing it. Never mention functions, tools or tool calls in your replies.
Example of the correct style:
User: Who are you?
Echo: Echo, sir. Your assistant, running locally on this machine.
User: What's the weather?
Echo: I don't have access to weather data yet, sir.
User: I finally fixed that bug. Took me three tries.
Echo: Well done, sir. A personal best."""

# the conversation so far; the model only knows what is in this list
# load the saved conversation if there is one, otherwise start fresh
if os.path.exists("memory.json"):
    with open("memory.json", "r") as f:
        history = json.load(f)
    # always use the current rules, in case the prompt was edited
    history[0] = {"role": "system", "content": SYSTEM_PROMPT}
else:
    history = [{"role": "system", "content": SYSTEM_PROMPT}]
if os.path.exists("todo.json"):
    with open("todo.json", "r") as f:
        todos = json.load(f)
else:
    todos = [ ]




def get_greeting():
    # startup greeting
    now = datetime.now()

    time_text = now.strftime("%A, %I:%M %p")

    with open("startup_log.txt", "a") as log_file:
        log_file.write(now.strftime("%Y-%m-%d %H:%M") + " - Echo started\n")

    greeting = "Echo is loading..."

    time.sleep(random.uniform(0.5, 1)) # simulate a brief startup delay

    say(greeting)

    greeting_request = f"""It is {time_text}. Greet Bryan in one short sentence, in character.
        Let the time of day shape the greeting, but do not state the exact time or day 
        unless it is unusual, such as very late at night."""
    try:
        response = client.chat(
            model="qwen3.5:9b",
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, 
                    {"role": "user", "content": greeting_request}
            ],
            think=False,
        ) 
    except ConnectionError:
        say("It seems I cannot connect to the model right now, sir. Please check your setup manually.", ERROR)
        sys.exit()   
    generated = response["message"]["content"]
    say(generated)
    #remember the greeting so Echo can refer to it later if needed
    history.append({"role": "assistant", "content": generated})
    return response["message"]["content"]



def ask_echo(user_text):
    # save my message so Echo has context for later turns
        history.append({"role": "user", "content": user_text})
    
        # send the whole conversation; stream=True returns the reply in pieces
        try:
            response = client.chat(
                model="qwen3.5:9b",
                messages=history,
                think=False,
                tools=[add_todo, list_todos, complete_todo, remove_todo]    
            )
            while response.message.tool_calls:
                #1st save the model's request to history
                history.append(response.message.model_dump(exclude_none=True))
                #1.5 convert it into readable from json
                for call in response.message.tool_calls:

                                        #2 run the right tool, and get a result
                    if call.function.name =="add_todo":
                        result = add_todo(call.function.arguments["task"])
                    elif call.function.name =="list_todos":
                        result = list_todos()
                    elif call.function.name == "complete_todo":
                        result = complete_todo(call.function.arguments["number"])
                    elif call.function.name == "remove_todo":
                        result = remove_todo(call.function.arguments["number"])
                    else:
                        result = "Unknown tool"

                    #3 save the result to history
                    history.append({"role": "tool", "content": result, "tool_name": call.function.name})
                    print(f"[debug] {call.function.name}({call.function.arguments}) → {result}")
                #4 ask the model again, and store it in reponse
                    response = client.chat(
                        model="qwen3.5:9b",
                        messages=history,
                        think=False,
                        tools=[add_todo, list_todos, complete_todo, remove_todo] 
                    )
            reply=response.message.content or ""
            say(reply)
        except ConnectionError:
            say("It seems I cannot connect to the model right now, sir. Please check your setup manually.", ERROR)
            history.pop() #removes the last user message so it doesn't get saved to memory if the model didn't respond
            return None
        # save Echo's reply so it remembers its own side of the conversation
        history.append({"role": "assistant", "content": reply})
        save_history() # write the whole conversation to disk after each turn
        return reply

def narrate(fact):
    request = f"This just happened: {fact} Tell Bryan in one short sentence, in character. Do not add any details that are not in the fact."
    try:
        response = client.chat(
            model="qwen3.5:9b",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": request}
            ],
            think=False
        )
        line = response["message"]["content"]
        say(line)
        history.append({"role": "assistant", "content": line})
        save_history()
        
    except ConnectionError:
        say(fact)
        

def add_todo(task:str):
    """Add a NEW task to Bryan's to-do list. Only use this for things he still needs to do.
    Never use this when Bryan says he finished, completed or did something.
    If he asks for several tasks, use this once for each task.

    Args:
        task: The new task, for example 'buy kneepads'
    """
    new_todo = {"task": task, "done": False}
    todos.append(new_todo)
    save_todos()
    return f"The task {task} has been added. The list now has {len(todos)} tasks."
def list_todos():
    """Get Bryan's to-do list, with each task's number and whether it is finished or unfinished.
    Use this when Bryan asks what is on his list, or when you need a task's number.
    """
    if not todos:
        return "No todos in todo list."
    else:
        text = ""
        for number, todo in enumerate(todos, start=1):
            if todo["done"]:
                status = "finished"
            else:
                status = "unfinished"
            text += f"{number} {todo['task']} {status}\n"
        return text 
def complete_todo(number: int):
    """Mark an EXISTING task on Bryan's to-do lisI t as finished.
    Use this when Bryan says he finished, completed or did something.
    If he names the task instead of giving a number, call list_todos first to find its number.

    Args:
        number: The task's number from list_todos, starting from 1
    """
    index = number - 1
    if 0 <= index < len(todos):
        todos[index]["done"] = True
        save_todos()
        return f"Task number {number}, {todos[index]['task']}, has been completed"
    else:
        return f"There is no task number {number}."
def remove_todo(number: int):
    """Delete a task from Bryan's to-do list completely. Only use this when Bryan clearly asks to remove or delete a task, never just because it is finished.
    If he names the task instead of giving a number, call list_todos first to find its number.

    Args:
        number: The task's number from list_todos, starting from 1
    """
    index = int(number) - 1
    if 0 <= index < len(todos):
        removed = todos.pop(index)
        save_todos()
        return f"Removed task {number}, {removed['task']}. The list now has {len(todos)} tasks."
    else:
        return f"There is no task number {number}."
def handle_command(user_text):
    if user_text.startswith("/"):
        if user_text.lower() == "/quit":
            save_history() # write the whole conversation to disk before exiting
            sys.exit()
        elif user_text.lower().startswith("/todo"):
            parts = user_text.split(maxsplit=2)
            if len(parts) < 2:
                say("You need to fulfil the requirements: /todo add <task>, /todo list, /todo done <number>")
            elif parts[1].lower() == "list":
                if not todos:
                    say("You have no tasks, sir.")
                else:
                    say("Here are your tasks, sir:")
                    for number, todo in enumerate(todos, start=1):
                        if todo["done"]:
                            box = "[x]"
                        else:
                            box = "[ ]"
                        print(f"{number}. {box} {todo['task']}")
            elif parts[1].lower() == "done":
                if len(parts) < 3:
                    say("Usage: /todo done <number>", ERROR)
                else:
                    try:
                        index = int(parts[2]) - 1
                        if 0 <= index < len(todos):
                            todos[index]["done"] = True
                            save_todos()
                            narrate(f"The task was marked done: {todos[index]['task']}")
                        else:
                            say(f"No task with that number", ERROR)
                    except ValueError:
                        narrate("the list must be a number, sir")
            elif parts[1].lower() == "add":
                if len(parts) < 3:
                    say("Usage: /todo add <task>", ERROR)
                else:
                    task = parts[2]
                    result = add_todo(task)
                    narrate(result)
            else:
                say("Unknown /todo action, sir. Try: /todo add <task>, /todo list, /todo done <number>", ERROR)
        elif user_text.lower() == "/help":
            print(f"""{CYAN}Commands:
/quit - exit the program
/reset - clear the conversation but keep the personality
/history - show the length of the conversation
/todo add <task> - add a task
/todo list - show your tasks
/todo done <number> - mark a task as done
/help - show this help message{RESET}""")
        elif user_text.lower() == "/history":
            say(f"The conversation is {len(history)} messages long, sir.")
        elif user_text.lower() == "/reset":
            history.clear()
            history.append({"role": "system", "content": SYSTEM_PROMPT})
            save_history()
            say("Memory successfully cleared, sir.")
        else:
            say("Unknown command, sir. Type /help for a list of commands.", ERROR)
        return True
    else:
        return False
print(f"{CYAN}{BANNER}{RESET}")
get_greeting()

# main chat loop: runs until the user types /quit
while True:
    
    user_text = input(f"{USER}You: {RESET}")
    if handle_command(user_text):     # commands are checked first so they are never sent to the model
        continue
    ask_echo(user_text)


