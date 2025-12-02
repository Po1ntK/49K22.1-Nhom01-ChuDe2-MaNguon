# bookings/views.py
from decimal import Decimal
import json
from datetime import datetime, date, time, timedelta
from django.http import JsonResponse
from django.db.models import Q


from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum

from .models import Bookings
from courts.models import Court
from accounts.models import Users



OPEN_HOURS_PER_DAY = 16
OPEN_HOUR = 7
CLOSE_HOUR = 18
SLOT_HOURS = 1

@login_required
def customer_booking(request):
    courts = Court.objects.all()

    # ===== Giới hạn ngày: hôm nay -> 7 ngày tiếp theo =====
    today = date.today()
    min_date = today
    max_date = today + timedelta(days=7)


    fully_booked_dates = []  # list 'YYYY-MM-DD'

    if courts.exists():
        courts_count = courts.count()


        bookings_sum = (
            Bookings.objects
            .filter(start_time__date__range=(min_date, max_date))
            .values('start_time__date', 'court')
            .annotate(total_hours=Sum('hours'))
        )


        full_courts_per_date = {}
        for row in bookings_sum:
            d = row['start_time__date']
            total_hours = row['total_hours'] or 0

            if total_hours >= OPEN_HOURS_PER_DAY:
                full_courts_per_date.setdefault(d, 0)
                full_courts_per_date[d] += 1


        for d, full_courts in full_courts_per_date.items():
            if full_courts >= courts_count:
                fully_booked_dates.append(d.strftime('%Y-%m-%d'))


    if request.method == 'POST':
        court_id = request.POST.get('court')
        date_str = request.POST.get('date')
        start_time_str = request.POST.get('start_time')
        end_time_str = request.POST.get('end_time')
        note = request.POST.get('note', '')


        if not (court_id and date_str and start_time_str and end_time_str):
            messages.error(request, "Vui lòng nhập đầy đủ thông tin.")
        else:
            try:
                start_datetime = datetime.strptime(
                    f"{date_str} {start_time_str}", "%Y-%m-%d %H:%M"
                )
                end_datetime = datetime.strptime(
                    f"{date_str} {end_time_str}", "%Y-%m-%d %H:%M"
                )
            except ValueError:
                messages.error(request, "Định dạng ngày/giờ không hợp lệ.")
                start_datetime = end_datetime = None

            if start_datetime and end_datetime:

                booking_date = start_datetime.date()

                if booking_date < min_date:
                    messages.error(request, "Không thể đặt ngày đã qua.")

                elif booking_date > max_date:
                    messages.error(request, "Chỉ được đặt trong 7 ngày tới.")

                elif booking_date.strftime('%Y-%m-%d') in fully_booked_dates:
                    messages.error(request, "Ngày này đã kín lịch, vui lòng chọn ngày khác.")

                elif end_datetime <= start_datetime:
                    messages.error(request, "Giờ kết thúc phải sau giờ bắt đầu.")
                else:
                    court = Court.objects.get(id=court_id)


                    overlap_exists = Bookings.objects.filter(
                        court=court,
                        start_time__lt=end_datetime,
                        end_time__gt=start_datetime,
                    ).exists()

                    if overlap_exists:
                        messages.error(
                            request,
                            "Khung giờ này sân đã được đặt, vui lòng chọn giờ khác."
                        )
                    else:

                        total_hours = (end_datetime - start_datetime).seconds / 3600
                        price_per_hour = court.price_per_hour
                        total_amount = Decimal(total_hours) * Decimal(price_per_hour)

                        Bookings.objects.create(
                            user=request.user,
                            court=court,
                            start_time=start_datetime,
                            end_time=end_datetime,
                            hours=Decimal(total_hours),
                            price_per_hour_snapshot=Decimal(price_per_hour),
                            total_amount=Decimal(total_amount),
                            note=note,
                            status='PENDING'
                        )

                        messages.success(
                            request,
                            "✅ Đặt lịch thành công! Vui lòng chờ xác nhận từ quản trị viên."
                        )


    context = {
        'courts': courts,
        'min_date': min_date,
        'max_date': max_date,
        'disabled_dates_json': json.dumps(fully_booked_dates),
    }
    return render(request, 'bookings/customer_booking.html', context)


@login_required
def get_slots(request):

    date_str = request.GET.get("date")
    court_id = request.GET.get("court_id")

    if not date_str or not court_id:
        return JsonResponse({"slots": []})

    try:
        selected_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        court = Court.objects.get(id=court_id)
    except (ValueError, Court.DoesNotExist):
        return JsonResponse({"slots": []})

    slots = []
    for h in range(OPEN_HOUR, CLOSE_HOUR):
        start_dt = datetime.combine(selected_date, time(h, 0))
        end_dt   = start_dt + timedelta(hours=SLOT_HOURS)


        has_booking = Bookings.objects.filter(
            court=court,
            status__in=["PENDING", "APPROVED"],
            start_time__lt=end_dt,
            end_time__gt=start_dt,
        ).exists()

        slots.append({
            "label": f"{h:02d}:00 - {h+1:02d}:00",
            "start": start_dt.strftime("%H:%M"),
            "end":   end_dt.strftime("%H:%M"),
            "is_booked": has_booking,
        })

    return JsonResponse({"slots": slots})