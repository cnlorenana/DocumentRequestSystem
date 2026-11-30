from django.contrib.admin.models import LogEntry
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db.models import Count, Avg, F, ExpressionWrapper, DurationField
from django.db import transaction
from .models import DocumentRequest, DocumentType, RequestHistory, Notification, User

def staff_login_view(request):
    if request.user.is_authenticated and request.user.role in ['STAFF', 'ADMIN']:
        return redirect('staff-dashboard')
    if request.method == 'POST':
        user = authenticate(
            request,
            username=request.POST.get('username'),
            password=request.POST.get('password')
        )
        if user and user.role in ['STAFF', 'ADMIN']:
            login(request, user)
            return redirect('staff-dashboard')
        messages.error(request, "Invalid credentials or insufficient permissions (Staff/Admin only).")
    return render(request, 'requests_app/login.html')

def staff_logout_view(request):
    logout(request)
    return redirect('staff-login')

@login_required(login_url='/portal/login/')
def staff_dashboard_view(request):
    if request.user.role not in ['STAFF', 'ADMIN']:
        return redirect('staff-login')

    status_filter = request.GET.get('status', '')
    qs = DocumentRequest.objects.select_related('student', 'document_type', 'assigned_staff').order_by('-created_at')
    if status_filter:
        qs = qs.filter(status=status_filter)

    # Metrics & Reporting
    all_reqs = DocumentRequest.objects.all()
    stats = {
        'total': all_reqs.count(),
        'pending': all_reqs.filter(status__in=['SUBMITTED', 'UNDER_VERIFICATION']).count(),
        'processing': all_reqs.filter(status='FOR_PROCESSING').count(),
        'ready': all_reqs.filter(status='READY_FOR_RELEASE').count(),
        'released': all_reqs.filter(status='RELEASED').count(),
    }

    # Average Turnaround Time (in hours) for released documents
    released_reqs = all_reqs.filter(status='RELEASED', released_at__isnull=False)
    avg_duration = released_reqs.annotate(
        duration=ExpressionWrapper(F('released_at') - F('created_at'), output_field=DurationField())
    ).aggregate(avg=Avg('duration'))['avg']
    stats['avg_turnaround_hours'] = round(avg_duration.total_seconds() / 3600, 1) if avg_duration else 0

    # Volume by Document Type
    by_doc_type = DocumentType.objects.annotate(req_count=Count('documentrequest'))

    staff_users = User.objects.filter(role__in=['STAFF', 'ADMIN'])
    recent_actions = LogEntry.objects.select_related('user', 'content_type').order_by('-action_time')[:10]

    return render(request, 'requests_app/dashboard.html', {
        'requests_list': qs,
        'requests': qs,
        'stats': stats,
        'by_doc_type': by_doc_type,
        'status_filter': status_filter,
        'staff_users': staff_users,
        'recent_actions': recent_actions,
    })

@login_required(login_url='/portal/login/')
@transaction.atomic
def update_request_web(request, pk):
    if request.method != 'POST' or request.user.role not in ['STAFF', 'ADMIN']:
        return redirect('staff-dashboard')

    doc_req = get_object_or_404(DocumentRequest, pk=pk)
    new_status = request.POST.get('status')
    remarks = request.POST.get('remarks', '').strip()
    staff_id = request.POST.get('assigned_staff')

    if staff_id:
        doc_req.assigned_staff_id = staff_id

    if new_status and new_status != doc_req.status:
        doc_req.status = new_status
        if new_status == 'REJECTED':
            doc_req.rejection_reason = request.POST.get('rejection_reason', remarks)
        elif new_status == 'RELEASED':
            doc_req.released_at = timezone.now()
            doc_req.recipient_name = request.POST.get('recipient_name', doc_req.student.get_full_name())
            doc_req.delivery_method = request.POST.get('delivery_method', 'Walk-in Pick-up')

        doc_req.save()
        log_msg = remarks or f"Updated to {doc_req.get_status_display()}"
        RequestHistory.objects.create(
            request=doc_req, status=new_status, remarks=log_msg, updated_by=request.user
        )
        Notification.objects.create(
            user=doc_req.student,
            title=f"Request {doc_req.request_number} Updated",
            message=f"Your {doc_req.document_type.name} request is now {doc_req.get_status_display()}. {log_msg}"
        )
        messages.success(request, f"Request {doc_req.request_number} updated to {doc_req.get_status_display()}.")
    else:
        doc_req.save()
        messages.info(request, f"Assignment saved for {doc_req.request_number}.")

    return redirect('staff-dashboard')