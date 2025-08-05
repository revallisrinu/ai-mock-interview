# interview/models.py

import uuid
from django.db import models
from django.contrib.auth.models import User



class Interview(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    job_role = models.CharField(max_length=100)
    experience = models.IntegerField()
    job_description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

class Question(models.Model):
    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name='questions')
    question_text = models.TextField()  
    answer = models.TextField(default='', blank=True) 

class UserAnswer(models.Model):

    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name='user_answers')

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='user_answers')

    user = models.ForeignKey(User, on_delete=models.CASCADE)

    response = models.TextField()  

    submitted_at = models.DateTimeField(auto_now_add=True)
