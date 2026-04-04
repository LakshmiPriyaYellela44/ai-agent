#!/usr/bin/env python3
"""
Interactive CLI for Multi-Repo Workflow with Chat Refinement
Demonstrates the full workflow:
1. Start multi-repo workflow from JIRA ticket
2. Review generated files
3. Chat with LLM for refinements
4. Approve and create PRs
"""

import asyncio
import requests
import json
from typing import Optional
import sys

# API Base URL
API_BASE = "http://localhost:8000/api"


class WorkflowClient:
    """Client for interacting with multi-repo workflow API"""
    
    def __init__(self, api_base: str = API_BASE):
        self.api_base = api_base
        self.session_id = None
        self.ticket_key = None
    
    def start_workflow(self, ticket_key: str, repo_urls: Optional[list] = None) -> dict:
        """Start multi-repo workflow"""
        print(f"\n{'='*70}")
        print(f"[CLIENT] Starting workflow for {ticket_key}")
        print(f"{'='*70}\n")
        
        url = f"{self.api_base}/workflow/multi-repo/start"
        
        payload = {
            "ticket_key": ticket_key,
            "repo_urls": repo_urls  # None = auto-extract from JIRA
        }
        
        response = requests.post(url, json=payload)
        
        if response.status_code != 200:
            print(f"[ERROR] Failed to start workflow: {response.text}")
            return None
        
        data = response.json()
        self.session_id = data["session_id"]
        self.ticket_key = ticket_key
        
        print(f"[OK] Workflow started")
        print(f"Session ID: {self.session_id}")
        print(f"Repositories: {data['repositories_processed']}")
        print(f"\nInitial Results:")
        
        for repo, result in data["results"].items():
            print(f"\n  Repository: {repo}")
            print(f"  Status: {result['status']}")
            print(f"  Files Created: {result['files_created']}")
            print(f"  Branch: {result['branch']}")
            if result.get('pr_url'):
                print(f"  PR: {result['pr_url']}")
        
        return data
    
    def get_status(self) -> dict:
        """Get current workflow status"""
        if not self.session_id:
            print("[ERROR] No active session")
            return None
        
        url = f"{self.api_base}/chat/{self.session_id}/status"
        response = requests.get(url)
        
        if response.status_code != 200:
            print(f"[ERROR] Failed to get status: {response.text}")
            return None
        
        return response.json()
    
    def get_chat_history(self) -> list:
        """Get full chat history"""
        if not self.session_id:
            print("[ERROR] No active session")
            return []
        
        url = f"{self.api_base}/chat/{self.session_id}/history"
        response = requests.get(url)
        
        if response.status_code != 200:
            print(f"[ERROR] Failed to get history: {response.text}")
            return []
        
        data = response.json()
        return data.get("messages", [])
    
    def send_chat_message(self, message: str) -> str:
        """Send chat message and get response"""
        if not self.session_id:
            print("[ERROR] No active session")
            return None
        
        print(f"\n[YOU] {message}\n")
        
        url = f"{self.api_base}/chat/{self.session_id}/message"
        
        payload = {
            "content": message,
            "session_id": self.session_id
        }
        
        response = requests.post(url, json=payload)
        
        if response.status_code != 200:
            print(f"[ERROR] Failed to send message: {response.text}")
            return None
        
        data = response.json()
        print(f"[ASSISTANT]\n{data['response']}\n")
        
        return data["response"]
    
    def refine_code(self, feedback: str) -> dict:
        """Send refinement feedback"""
        if not self.session_id:
            print("[ERROR] No active session")
            return None
        
        print(f"\n[REFINING] Applying feedback...")
        
        url = f"{self.api_base}/chat/{self.session_id}/refine"
        
        payload = {
            "session_id": self.session_id,
            "feedback": feedback
        }
        
        response = requests.post(url, json=payload)
        
        if response.status_code != 200:
            print(f"[ERROR] Failed to refine: {response.text}")
            return None
        
        data = response.json()
        
        print(f"\n[REFINEMENT RESPONSE]")
        print(f"{data['refinement_response']}")
        print(f"\nSuggestions: {data['suggestions_count']}")
        
        return data
    
    def approve_and_create_prs(self, comments: Optional[str] = None) -> dict:
        """Approve changes and create PRs"""
        if not self.session_id:
            print("[ERROR] No active session")
            return None
        
        print(f"\n{'='*70}")
        print(f"[APPROVAL] Creating PRs for refined code")
        print(f"{'='*70}\n")
        
        url = f"{self.api_base}/workflow/{self.session_id}/approve"
        
        payload = {
            "session_id": self.session_id,
            "comments": comments
        }
        
        response = requests.post(url, json=payload)
        
        if response.status_code != 200:
            print(f"[ERROR] Failed to approve: {response.text}")
            return None
        
        data = response.json()
        
        print(f"[OK] Approval complete\n")
        
        for repo, pr_result in data["pr_results"].items():
            print(f"Repository: {repo}")
            print(f"  PR: {pr_result['pr_url']}")
            print(f"  Files: {pr_result['files_created']}")
            print()
        
        return data
    
    def interactive_session(self):
        """Run interactive refinement session"""
        print(f"\n{'='*70}")
        print(f"[INTERACTIVE SESSION] Chat-based code refinement")
        print(f"{'='*70}\n")
        
        print("Commands:")
        print("  'status' - Show workflow status")
        print("  'history' - Show full chat history")
        print("  'refine <feedback>' - Refine code based on feedback")
        print("  'approve' - Approve and create PRs")
        print("  'quit' - Exit without approval")
        print()
        
        while True:
            try:
                user_input = input("\n[INPUT] Enter message or command: ").strip()
                
                if not user_input:
                    continue
                
                elif user_input.lower() == "quit":
                    print("[INFO] Exiting without approval")
                    break
                
                elif user_input.lower() == "status":
                    status = self.get_status()
                    if status:
                        print(f"\n[STATUS]")
                        print(f"  Ticket: {status['ticket']}")
                        print(f"  Workflow Status: {status['status']}")
                        print(f"  Messages: {status['message_count']}")
                        print(f"  Suggestions: {status['suggestions_count']}")
                        print(f"  Repositories: {status['repositories']}")
                        print(f"  Approved: {status['approved']}")
                
                elif user_input.lower() == "history":
                    history = self.get_chat_history()
                    print(f"\n[CHAT HISTORY] ({len(history)} messages)\n")
                    for msg in history:
                        role = msg["role"].upper()
                        print(f"[{role}] {msg['timestamp']}")
                        print(f"{msg['content']}\n")
                
                elif user_input.lower().startswith("refine "):
                    feedback = user_input[7:]
                    self.refine_code(feedback)
                
                elif user_input.lower() == "approve":
                    comments = input("Any final comments? (press Enter to skip): ").strip()
                    result = self.approve_and_create_prs(comments if comments else None)
                    if result:
                        print("\n[SUCCESS] Workflow completed. PRs created for all repos!")
                        break
                
                else:
                    # Regular chat message
                    self.send_chat_message(user_input)
            
            except KeyboardInterrupt:
                print("\n[INFO] Interrupted by user")
                break
            
            except Exception as e:
                print(f"[ERROR] {str(e)}")


def main():
    """Main CLI entry point"""
    print(f"\n{'='*70}")
    print(f"AI CODE AGENT - Multi-Repo Workflow with Chat Refinement")
    print(f"{'='*70}\n")
    
    # Parse command line arguments
    if len(sys.argv) < 2:
        print("Usage: python multi_repo_client.py <ticket_key> [repo_url1] [repo_url2] ...")
        print("\nExample:")
        print("  python multi_repo_client.py KAN-8")
        print("  python multi_repo_client.py KAN-8 https://github.com/user/repo1.git")
        sys.exit(1)
    
    ticket_key = sys.argv[1]
    repo_urls = sys.argv[2:] if len(sys.argv) > 2 else None
    
    # Initialize client
    client = WorkflowClient()
    
    # Start workflow
    result = client.start_workflow(ticket_key, repo_urls)
    if not result:
        print("[ERROR] Failed to start workflow")
        sys.exit(1)
    
    # Enter interactive session
    client.interactive_session()
    
    print(f"\n{'='*70}")
    print(f"[COMPLETE] Multi-repo workflow session ended")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
