from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase
from .models import User, DocumentType, DocumentRequest, RequestHistory, Notification


class DocumentRequestSystemTests(APITestCase):
    def setUp(self):
        self.student1 = User.objects.create_user(
            username='student1',
            password='Password123!',
            first_name='Juan',
            last_name='Dela Cruz',
            role='STUDENT',
            student_id='2026-0001',
            program='BS Computer Science',
        )
        self.student2 = User.objects.create_user(
            username='student2',
            password='Password123!',
            first_name='Maria',
            last_name='Santos',
            role='STUDENT',
            student_id='2026-0002',
            program='BS Information Technology',
        )
        self.staff = User.objects.create_user(
            username='staff1',
            password='Password123!',
            first_name='Ana',
            last_name='Reyes',
            role='STAFF',
        )
        self.doc_type = DocumentType.objects.create(
            name='Transcript of Records (TOR)',
            description='Official academic transcript',
            requirements_guide='Valid School ID and Clearance Form',
            processing_days=5,
            is_active=True,
        )

    def test_login_returns_token_and_user_role(self):
        res = self.client.post('/api/auth/login/', {
            'username': 'student1',
            'password': 'Password123!',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('token', res.data)
        self.assertEqual(res.data['user']['role'], 'STUDENT')

    def test_unauthenticated_access_blocked(self):
        res = self.client.get('/api/requests/')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_student_creates_request_with_valid_attachment_and_history(self):
        self.client.force_authenticate(user=self.student1)
        valid_file = SimpleUploadedFile('id_card.png', b'\x89PNG\r\n\x1a\n', content_type='image/png')
        res = self.client.post('/api/requests/', {
            'document_type': self.doc_type.id,
            'copies': 2,
            'purpose': 'Scholarship application',
            'attachment': valid_file,
        }, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data['request_number'].startswith('REQ-'))
        self.assertEqual(res.data['status'], 'SUBMITTED')
        self.assertEqual(res.data['copies'], 2)
        self.assertEqual(RequestHistory.objects.count(), 1)

    def test_rejects_invalid_attachment_extension(self):
        self.client.force_authenticate(user=self.student1)
        bad_file = SimpleUploadedFile('malware.exe', b'MZ', content_type='application/octet-stream')
        res = self.client.post('/api/requests/', {
            'document_type': self.doc_type.id,
            'copies': 1,
            'purpose': 'Employment',
            'attachment': bad_file,
        }, format='multipart')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('attachment', res.data)

    def test_student_cannot_view_other_students_requests_or_transition(self):
        req = DocumentRequest.objects.create(
            student=self.student1,
            document_type=self.doc_type,
            copies=1,
            purpose='Board Exam',
        )
        self.client.force_authenticate(user=self.student2)
        list_res = self.client.get('/api/requests/')
        items = list_res.data['results'] if 'results' in list_res.data else list_res.data
        self.assertEqual(len(items), 0)

        self.client.force_authenticate(user=self.student1)
        trans_res = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'UNDER_VERIFICATION',
        }, format='json')
        self.assertEqual(trans_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_full_staff_workflow_release_and_notification(self):
        req = DocumentRequest.objects.create(
            student=self.student1,
            document_type=self.doc_type,
            copies=1,
            purpose='Employment',
        )
        self.client.force_authenticate(user=self.staff)

        bad_jump = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'RELEASED',
            'recipient_name': 'Juan Dela Cruz',
            'delivery_method': 'Walk-in Pickup',
        }, format='json')
        self.assertEqual(bad_jump.status_code, status.HTTP_400_BAD_REQUEST)

        r1 = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'UNDER_VERIFICATION',
            'assigned_staff_id': self.staff.id,
            'remarks': 'Checking submitted ID.',
        }, format='json')
        self.assertEqual(r1.status_code, status.HTTP_200_OK)

        r2 = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'FOR_PROCESSING',
            'remarks': 'Requirements verified.',
        }, format='json')
        self.assertEqual(r2.status_code, status.HTTP_200_OK)

        r3 = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'READY_FOR_RELEASE',
            'remarks': 'Document signed and sealed.',
        }, format='json')
        self.assertEqual(r3.status_code, status.HTTP_200_OK)

        r4_fail = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'RELEASED',
        }, format='json')
        self.assertEqual(r4_fail.status_code, status.HTTP_400_BAD_REQUEST)

        r4 = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'RELEASED',
            'recipient_name': 'Juan Dela Cruz',
            'delivery_method': 'Walk-in Pickup',
            'remarks': 'Claimed at Registrar Window 2.',
        }, format='json')
        self.assertEqual(r4.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(r4.data['released_at'])
        self.assertEqual(r4.data['recipient_name'], 'Juan Dela Cruz')
        self.assertEqual(Notification.objects.filter(user=self.student1).count(), 4)

    def test_rejection_requires_reason(self):
        req = DocumentRequest.objects.create(
            student=self.student1,
            document_type=self.doc_type,
            copies=1,
            purpose='Transfer',
        )
        self.client.force_authenticate(user=self.staff)
        missing_reason = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'REJECTED',
        }, format='json')
        self.assertEqual(missing_reason.status_code, status.HTTP_400_BAD_REQUEST)

        with_reason = self.client.patch(f'/api/requests/{req.id}/transition/', {
            'status': 'REJECTED',
            'rejection_reason': 'Blurry student ID upload.',
        }, format='json')
        self.assertEqual(with_reason.status_code, status.HTTP_200_OK)
        self.assertEqual(with_reason.data['rejection_reason'], 'Blurry student ID upload.')
