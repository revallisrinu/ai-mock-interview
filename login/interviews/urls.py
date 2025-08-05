from django.urls import path
from .views import CreateInterview,InterviewQuestionList,SubmitAnswerView,UserAnswerListView,InterviewListAPIView,evaluate_answer

urlpatterns = [
    path('create/', CreateInterview.as_view(), name='create-interview'),

    path('interview/<uuid:uuid>/', InterviewQuestionList.as_view(), name='interview-questions'), # to get questions from db

    path("questions/<int:question_id>/user/<int:user_id>/submit-answer/", SubmitAnswerView.as_view(), name="submit_answer"),
    path('user-answers/<int:user_id>/<int:interview_id>/', UserAnswerListView.as_view(), name='user-answer-list'),
    path('interviews/', InterviewListAPIView.as_view(), name='interview-list'),
    path('evaluate/<int:user_id>/<int:interview_id>/', evaluate_answer),

]
