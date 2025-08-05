# interview/serializers.py
from rest_framework import serializers
from .models import UserAnswer,Question,Interview

class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ['id', 'question_text', 'answer','interview_id'] 

class AnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserAnswer
        fields = '__all__'



class InterviewSerializer(serializers.ModelSerializer):
    created_by = serializers.CharField(source='user.username', read_only=True) 

    class Meta:
        model = Interview
        fields = [
            'id',
            'uuid',
            'job_role',
            'experience',
            'job_description',
            'created_by',
            'created_at'
        ]
