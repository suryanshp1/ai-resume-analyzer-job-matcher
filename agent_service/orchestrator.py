import os
import json
from typing import Dict, Any, List
import autogen
from autogen import UserProxyAgent, AssistantAgent, GroupChat, GroupChatManager

class AgentOrchestrator:
    def __init__(self):
        self.config_list = [
            {
                'model': 'gpt-4o-mini',
                'api_key': os.environ.get("OPENAI_API_KEY")
            }
        ]
        self.llm_config = {"config_list": self.config_list, "cache_seed": None}
        
    def analyze_resume_compatibility(self, resume_str: str, job_description: str) -> Dict[str, Any]:
        """
        Orchestrates the multi-agent workflow to analyze resume vs job.
        """
        
        # 1. Define Agents
        user_proxy = UserProxyAgent(
            name="User_Proxy",
            system_message="A human user acting as a bridge. Execute the conversation.",
            code_execution_config=False,
            human_input_mode="NEVER",
            is_termination_msg=lambda x: x.get("content", "").rstrip().endswith("TERMINATE")
        )
        
        resume_agent = AssistantAgent(
            name="Resume_Analyst",
            system_message="You are an expert Resume Parser. Extract key skills, experiences, and summary from the resume text provided. Be concise.",
            llm_config=self.llm_config
        )
        
        job_agent = AssistantAgent(
            name="Job_Analyst",
            system_message="You are an expert Talent Acquisition Specialist. Extract key requirements, hard skills, soft skills, and cultural fit from the job description.",
            llm_config=self.llm_config
        )
        
        matcher = AssistantAgent(
            name="Matcher",
            system_message="You are a Hiring Manager. Compare the Resume Profile and Job Profile. Score the match from 0.0 to 1.0. List matched skills and missing skills. Output JSON format.",
            llm_config=self.llm_config
        )
        
        advisor = AssistantAgent(
            name="Career_Coach",
            system_message="You are a Career Coach. Based on the Matcher's output, provide 3 concrete, actionable steps to improve the resume or skills for this specific job. Critique the matcher's analysis if it seems off.",
            llm_config=self.llm_config
        )
        
        critic = AssistantAgent(
            name="Critic",
            system_message="You are a rigorous Auditor. Review the output of the Career Coach and Matcher. Ensure no hallucinations. Ensure advice is actionable. If satisfied, output the final result in valid JSON format. The JSON MUST strictly follow this schema: {\"match_score\": float (0.0-1.0), \"match_summary\": string, \"actionable_steps\": [{\"step\": string, \"action\": string, \"outcome\": string}]}. Follow the JSON with 'TERMINATE'. If not using JSON, ask them to reformat.",
            llm_config=self.llm_config
        )

        # 2. Setup Group Chat
        groupchat = GroupChat(
            agents=[user_proxy, resume_agent, job_agent, matcher, advisor, critic],
            messages=[],
            max_round=12
        )
        manager = GroupChatManager(groupchat=groupchat, llm_config=self.llm_config)

        # 3. Initiate Chat
        message = f"""
        Analyze the compatibility between this Resume and Job.
        
        RESUME:
        {resume_str}
        
        JOB DESCRIPTION:
        {job_description}
        
        Steps:
        1. Resume_Analyst extracts info.
        2. Job_Analyst extracts info.
        3. Matcher compares them.
        4. Career_Coach advises.
        5. Critic validates and outputs JSON.
        """
        
        chat_results = user_proxy.initiate_chat(manager, message=message)
        
        # 4. Extract Result
        # We assume the last message from Critic contains the JSON.
        # Ideally we parse it.
        # For simplicity, we return the synthesis.
        
        last_msg = chat_results.chat_history[-1]['content']
        # Try to find JSON block
        try:
             # simple heuristic to find json
            import re
            json_match = re.search(r'\{.*\}', last_msg, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(0))
            else:
                 return {"raw_output": last_msg, "error": "No JSON found"}
        except Exception as e:
            return {"raw_output": last_msg, "error": str(e)}

