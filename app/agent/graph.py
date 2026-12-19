"""
JEE SENSE AI — LangGraph Multi-Tool Agent Workflow.
Orchestrates autonomous intent routing, database analytical querying,
and hybrid past-year question retrieval into verified answers.
"""

from __future__ import annotations
import asyncio
import os
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from app.agent.tools import analytical_query_tool, hybrid_search_tool


class AgentState(TypedDict):
    query: str
    intent: str
    tool_input: str
    tool_output: str
    final_response: str


async def router_node(state: AgentState) -> dict:
    """Classifies user query intent: analytics vs retrieval."""
    q_lower = state["query"].lower()
    
    # Check for analytical / weightage intent
    if any(k in q_lower for k in ["weightage", "highest yield", "top chapters", "importance", "how many questions", "distribution", "stats", "eras"]):
        intent = "analytics"
        if "math" in q_lower:
            tool_input = ("top_units", "Mathematics")
        elif "physic" in q_lower:
            tool_input = ("top_units", "Physics")
        elif "chem" in q_lower:
            tool_input = ("top_units", "Chemistry")
        elif "era" in q_lower:
            tool_input = ("era_stats", "")
        else:
            # Check if mentions specific chapter
            tool_input = ("chapter_weightage", state["query"])
    else:
        intent = "retrieval"
        tool_input = ("hybrid_search", state["query"])
        
    return {
        "intent": intent,
        "tool_input": tool_input[1] if isinstance(tool_input, tuple) else tool_input
    }


async def tool_execution_node(state: AgentState) -> dict:
    """Executes the selected deterministic tool."""
    intent = state["intent"]
    inp = state["tool_input"]
    
    if intent == "analytics":
        q_lower = state["query"].lower()
        if "math" in q_lower:
            out = await analytical_query_tool("top_units", "Mathematics")
        elif "physic" in q_lower:
            out = await analytical_query_tool("top_units", "Physics")
        elif "chem" in q_lower:
            out = await analytical_query_tool("top_units", "Chemistry")
        elif "era" in q_lower:
            out = await analytical_query_tool("era_stats", "")
        else:
            out = await analytical_query_tool("chapter_weightage", inp)
    else:
        out = await hybrid_search_tool(inp, top_k=3)
        
    return {"tool_output": out}


async def synthesis_node(state: AgentState) -> dict:
    """Synthesizes tool output into a clear, grounded response with citations."""
    intent = state["intent"]
    tool_out = state["tool_output"]
    query = state["query"]
    
    if intent == "analytics":
        resp = f"### 📊 JEE Sense AI — Historical Syllabus Analytics\n\n{tool_out}\n\n*Source: 23-Year Corpus (173 Papers, 15,825 Questions, 2002–2025)*"
    else:
        resp = f"### 🔍 Retrieved Official Past Year Questions for: *\"{query}\"*\n\n{tool_out}\n\n*Verified by deterministic hybrid search (dense embeddings + PostgreSQL full-text RRF).* "
        
    return {"final_response": resp}


def build_jee_agent():
    """Builds and compiles the LangGraph state machine."""
    workflow = StateGraph(AgentState)
    
    workflow.add_node("router", router_node)
    workflow.add_node("tool_executor", tool_execution_node)
    workflow.add_node("synthesizer", synthesis_node)
    
    workflow.add_edge(START, "router")
    workflow.add_edge("router", "tool_executor")
    workflow.add_edge("tool_executor", "synthesizer")
    workflow.add_edge("synthesizer", END)
    
    return workflow.compile()


# Singleton compiled agent
agent_app = build_jee_agent()


async def ask_agent(query: str) -> str:
    """Direct entrypoint for agent query execution."""
    res = await agent_app.ainvoke({
        "query": query,
        "intent": "",
        "tool_input": "",
        "tool_output": "",
        "final_response": ""
    })
    return res["final_response"]
