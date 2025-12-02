from django.core.paginator import Paginator
from django.shortcuts import render, get_object_or_404
from .models import Post

def news_list(request):
    posts = Post.objects.all().order_by("-created_at")

    paginator = Paginator(posts, 6)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(request, 'news/news_list.html', {'posts': posts})

def news_detail(request, slug):
    post = get_object_or_404(Post, slug=slug)

    post.views += 1
    post.save()

    related_posts = Post.objects.exclude(id=post.id).order_by("-created_at")[:3]

    return render(request, "news/news_detail.html", {
        "post": post,
        "related_posts": related_posts
    })


