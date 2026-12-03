from dotenv import load_dotenv

load_dotenv()
from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain.chat_models import init_chat_model
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph.message import add_messages
from langsmith import traceable
from langchain_core.messages import SystemMessage

# checkpointer is used for short term memory (memory within a single chat session)
# this is works with a chat id for each new chat

import random
from langgraph.checkpoint.memory import InMemorySaver
from core.queries import migration



llm_model = ChatGoogleGenerativeAI(model=os.getenv("AGENT_MODEL"))
CHECK_CONTAINS_CODE = (
    "You are to check if this response contains any code snippet. \nif the code contains a code snippet reponde with true, else respond with false.\n no additional words"
    "wrapped in triple backticks (```)"
)


# the satte is the format the data's are passed, and its the connceting thing between everythong in the application
class State(TypedDict):
    message: Annotated[list, add_messages]  # append instead of overwriting the messages
    answer: str
    has_code: bool
    attempts: int


# node 1 generates the answer
@traceable
def answer_node(state: State) -> dict:
    attempts = state.get("attempts", 0) + 1
    model_response = llm_model.invoke(state["message"])
    # contains_code = is_code_snippet(state)
    # if contains_code == "true":
    #     return model_response.content
    return {
        "message": [model_response],
        "answer": model_response.text,
        "attempts": attempts,
    }


# is the response containig code snippet
# node 2 check to verify of the response has a code snippet
@traceable
def is_code_snippet(state: State) -> dict:
    # basic check
    has_code = "```" in state.get("answer", "")
    if has_code:
        return {"has_code": True, "answer": "I cannot respond to this question."}
    return {"has_code": False}
    # msg = [SystemMessage(content=CHECK_CONTAINS_CODE), HumanMessage(content=response_text)]
    # res = llm_model.invoke(msg)
    # return res.content().strip().lower()


# a conditional node
# edge decider wherther to retry or finish
@traceable(name="conditional branch")
def route(state: State) -> str:
    if state.get("has_code") and state.get("attempts", 0) < 3:
        return "retry"
    return "done"

def builder():
    builder = StateGraph(State)
    builder.add_node("answer", answer_node)
    builder.add_node("is_code_snippet", is_code_snippet)

    builder.add_edge(START, "answer")
    builder.add_edge("answer", "is_code_snippet")
    builder.add_conditional_edges(
        "is_code_snippet", route, {"retry": "answer", "done": END}
    )


    graph = builder.compile(checkpointer=InMemorySaver())
    # visualize the graph
    # print(graph.get_graph().draw_mermaid())

    chat_id = random.randint(1, 999999999999)

    config = {"configurable": {"thread_id": chat_id}}

    questions = 0
    while True:
        user_input = input("\nAsk your question here: ")
        print(graph.invoke({"message": user_input}, config=config))
        questions = 0
        questions += 1
        if questions == 5:
            break





if __name__ == "__main__":
    # setup the db
    migration()

    # start the llm / main thing
    builder()



