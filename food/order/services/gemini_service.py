# order/services/gemini_service.py
import os
import google.generativeai as genai
from datetime import datetime, timedelta
import json
import logging

logger = logging.getLogger(__name__)

GEMINI_API_KEY='AIzaSyDmbfdeCt5cDlJf9m1UGVPEd7qeX7a6FGo'

class GeminiService:
    def __init__(self):
        api_key = GEMINI_API_KEY
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")
        
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash')
    
    def extract_order_details(self, message, vendor_name):
        """
        Extract order details from a WhatsApp message using Gemini AI.
        
        Args:
            message (str): The WhatsApp message text
            vendor_name (str): Name of the vendor who sent the message
            
        Returns:
            dict: Structured order details
        """
        try:
            # Create a structured prompt for Gemini
            prompt = f"""
            Extract the following details from this food order message from vendor {vendor_name}:
            
            Message: "{message}"
            
            Please return a valid JSON object with these fields:
            - items: array of objects with "name", "quantity" 
            - delivery_date: the date when the vendor wants the order (YYYY-MM-DD format)
            - special_instructions: any special instructions (or null if none)
            
            If the delivery date is not specified, assume it's for tomorrow.
            Today's date is {datetime.now().strftime('%Y-%m-%d')}.
            
            Example output:
            {{
                "items": [
                    {{"name": "idli", "quantity": 2}}
                ],
                "delivery_date": "2025-04-29",
                "special_instructions": null
            }}
            """
            
            response = self.model.generate_content(prompt)
            
            # Extract the JSON part from the response
            json_text = response.text
            if "```json" in json_text:
                json_text = json_text.split("```json")[1].split("```")[0].strip()
            elif "```" in json_text:
                json_text = json_text.split("```")[1].split("```")[0].strip()
            
            order_details = json.loads(json_text)
            
            # Validate and format the response
            if "delivery_date" not in order_details or not order_details["delivery_date"]:
                # Default to tomorrow if not specified
                tomorrow = datetime.now() + timedelta(days=1)
                order_details["delivery_date"] = tomorrow.strftime('%Y-%m-%d')
                
            return order_details
            
        except Exception as e:
            logger.error(f"Error extracting order details: {str(e)}")
            # Return a default structure in case of error
            tomorrow = datetime.now() + timedelta(days=1)
            return {
                "items": [],
                "delivery_date": tomorrow.strftime('%Y-%m-%d'),
                "special_instructions": None,
                "error": str(e)
            }