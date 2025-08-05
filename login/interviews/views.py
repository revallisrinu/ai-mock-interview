from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Interview, Question
from django.contrib.auth.models import User
from django.conf import settings
import json
import requests
import re
from rest_framework import status
from .models import Interview, Question,UserAnswer
from .serializers import QuestionSerializer,AnswerSerializer,InterviewSerializer
from django.utils import timezone
from difflib import SequenceMatcher
from rest_framework.decorators import api_view
from django.http import JsonResponse



class CreateInterview(APIView):
    
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        if not user or not user.is_authenticated:
            return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

        job_role = request.data.get("job_role")
        experience = request.data.get("experience")
        job_description = request.data.get("job_description")

        # Validate required fields
        if not all([job_role, experience, job_description]):
            return Response({"error": "All fields are required"}, status=status.HTTP_400_BAD_REQUEST)

        interview = None
        try:
            # Create interview first
            interview = Interview.objects.create(
                user=user,
                job_role=job_role,
                experience=experience,
                job_description=job_description
            )

            # print(f"Interview created with ID: {interview.uuid}")

            prompt = f"""Generate exactly 5 interview questions with brief 2-3 line answers for {job_role} position ({experience} years experience). Job description: {job_description}. Return ONLY a valid JSON array with "question" and "answer" fields. No additional text or explanations."""

            # print(f"Calling Gemini API with prompt...")

            # Call Gemini API
            response = requests.post(
                'https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent',
                headers={'Content-Type': 'application/json'},
                params={'key': settings.GEMINI_API_KEY},
                json={
                    "contents": [{"parts": [{"text": prompt}]}]
                },
                timeout=30  # Add timeout
            )
            
            # print(f"Gemini API Status Code: {response.status_code}")
            
            if response.status_code != 200:
                print(f"Gemini API Error: {response.text}")
                # Delete the interview if API fails
                if interview:
                    interview.delete()
                return Response({
                    "error": "Failed to generate questions", 
                    "details": f"API Status: {response.status_code}"
                }, status=500)
            
            result = response.json()
            # print(f"Gemini API Response received")
            
            # Check if response has expected structure
            if 'candidates' not in result or not result['candidates']:
                print(f"Invalid API response structure: {result}")
                if interview:
                    interview.delete()
                return Response({"error": "Invalid API response structure"}, status=500)
            
            content = result['candidates'][0]['content']['parts'][0]['text']
            # print(f"Raw Content: {content[:200]}...")  # Print first 200 chars
            
            # Clean markdown formatting
            if content.startswith('```json'):
                content = content.strip('```json').strip('```').strip()
            elif content.startswith('```'):
                content = content.strip('```').strip()
            
            # Extract JSON array using regex
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if json_match:
                json_content = json_match.group(0)
            else:
                json_content = content
            
            # print(f"JSON Content to parse: {json_content[:200]}...")
            
            # Parse JSON
            qa_pairs = json.loads(json_content)
            
            if not isinstance(qa_pairs, list):
                raise ValueError("Expected JSON array")
            
            # print(f"Successfully parsed {len(qa_pairs)} QA pairs")

            # Create questions
            questions_created = 0
            for i, pair in enumerate(qa_pairs):
                if not isinstance(pair, dict) or 'question' not in pair or 'answer' not in pair:
                    print(f"Invalid QA pair at index {i}: {pair}")
                    continue
                    
                question_obj = Question.objects.create(
                    interview=interview,
                    question_text=pair['question'],
                    answer=pair['answer']
                )
                questions_created += 1
                # print(f"Created question {questions_created}: {question_obj.text[:50]}...")
            
            if questions_created == 0:
                print("No questions were created!")
                if interview:
                    interview.delete()
                return Response({"error": "Failed to create any questions"}, status=500)
            
            # print(f"Successfully created {questions_created} questions")
            
            return Response({
                "interview_id": str(interview.uuid),
                "questions_created": questions_created
            }, status=status.HTTP_201_CREATED)
                
        except json.JSONDecodeError as e:
            print(f"JSON Decode Error: {e}")
            print(f"Content that failed to parse: {json_content if 'json_content' in locals() else 'No content'}")
            if interview:
                interview.delete()
            return Response({"error": "Failed to parse API response as JSON", "details": str(e)}, status=500)
            
        except KeyError as e:
            print(f"KeyError in API response: {e}")
            if interview:
                interview.delete()
            return Response({"error": "Missing expected fields in API response", "details": str(e)}, status=500)
            
        except requests.exceptions.RequestException as e:
            print(f"Request Exception: {e}")
            if interview:
                interview.delete()
            return Response({"error": "Failed to call AI API", "details": str(e)}, status=500)
            
        except Exception as e:
            print(f"Unexpected Exception: {e}")
            print(f"Exception type: {type(e)}")
            if interview:
                interview.delete()
            return Response({"error": "Unexpected error occurred", "details": str(e)}, status=500)
        

class InterviewListAPIView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        interviews = Interview.objects.filter(user=user).order_by('-created_at')
        serializer = InterviewSerializer(interviews, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    

class InterviewQuestionList(APIView):
    
    def get(self, request, uuid):
        try:
            interview = Interview.objects.get(uuid=uuid)
            questions = Question.objects.filter(interview=interview)
            serializer = QuestionSerializer(questions, many=True)
            return Response({"questions": serializer.data}, status=status.HTTP_200_OK)
        except Interview.DoesNotExist:
            return Response({"error": "Interview not found"}, status=status.HTTP_404_NOT_FOUND)
        

# For Post user_answers

class SubmitAnswerView(APIView):
    def post(self, request, question_id, user_id):  
        response_text = request.data.get("response")

        print("DATA RECEIVED:", request.data)

        if not response_text:
            return Response({"detail": "Response is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            question = Question.objects.get(id=question_id)
        except Question.DoesNotExist:
            return Response({"detail": "Question not found."}, status=status.HTTP_404_NOT_FOUND)

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        # Use update_or_create instead of create
        user_answer, created = UserAnswer.objects.update_or_create(
            interview=question.interview,
            question=question,
            user=user,
            defaults={
                'response': response_text,
                'submitted_at': timezone.now()
            }
        )

        serializer = AnswerSerializer(user_answer)
        
        # Return different status codes based on whether it was created or updated
        status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(serializer.data, status=status_code)
    
# For get user_answers

class UserAnswerListView(APIView):
    def get(self, request, user_id, interview_id):
        answers = UserAnswer.objects.filter(user__id=user_id, interview__id=interview_id)
        if not answers.exists():
            return Response({"detail": "No answers found."}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = AnswerSerializer(answers, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

def clean_text(text):
    return re.sub(r'[^\w\s]', '', text).strip().lower()

@api_view(['GET'])
def evaluate_answer(request, user_id, interview_id):
    user_answers = UserAnswer.objects.filter(user_id=user_id, interview_id=interview_id)

    if not user_answers.exists():
        return Response({"error": "User answers not found"}, status=404)

    total_questions = user_answers.count()
    total_score = 0
    max_score_per_question = 5
    feedback_list = []

    for ans in user_answers:
        system_answer = clean_text(ans.question.answer)
        user_response = clean_text(ans.response)

        if system_answer == user_response:
            score = 5
            result = "✅ Correct"
        elif system_answer in user_response or user_response in system_answer:
            score = 3
            result = "🟡 Partially Correct"
        elif len(user_response) > 0:
            score = 1
            result = "❌ Incorrect"
        else:
            score = 0
            result = "⚠️ No Answer"

        total_score += score

        feedback_list.append({
            "question": ans.question.question_text,
            "your_answer": ans.response,
            "correct_answer": ans.question.answer,
            "score_out_of_5": score,
            "result": result
        })

    max_total_score = total_questions * max_score_per_question

    # Comment based on score
    percentage = total_score / max_total_score
    if percentage == 1:
        comment = "🌟 Extraordinary!"
    elif percentage >= 0.7:
        comment = "👍 Great Job!"
    elif percentage >= 0.4:
        comment = "🙂 Not Bad, Keep Trying!"
    else:
        comment = "👎 Better luck next time."

    return Response({
        "score": f"{total_score} / {max_total_score}",
        "percentage": round(percentage * 100, 2),
        "comment": comment,
        "feedback": feedback_list
    })