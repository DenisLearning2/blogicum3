from django.shortcuts import render, get_object_or_404
from django.contrib.auth import get_user_model
from blog.models import Post, Category, Comment
from .forms import CommentForm
from django.http import Http404
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from django.urls import reverse_lazy, reverse
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.paginator import Paginator
from django.db.models import Count
from . import forms

User = get_user_model()

class ProfileUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = User
    template_name = 'blog/user.html'
    fields = ['username', 'first_name', 'last_name', 'email']
    slug_field = 'username'
    slug_url_kwarg = 'username'
    
    def test_func(self):
        return self.get_object() == self.request.user 
        
    def get_success_url(self):
        return reverse_lazy('blog:profile', kwargs={'username': self.object.username})

class PostCreateView(LoginRequiredMixin, CreateView):
    form_class = forms.PostForm
    template_name = 'blog/create.html'
    
    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)
    
    def get_success_url(self):
        return reverse_lazy('blog:profile', kwargs={'username': self.request.user.username})

class ProfileDetailView(DetailView):
    model = User
    template_name = 'blog/profile.html'
    context_object_name = 'profile'
    slug_field = 'username'
    slug_url_kwarg = 'username'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        posts = Post.objects.filter(
            author=self.object,
            is_published=True,
            category__is_published=True,
            pub_date__lte=timezone.now()
        ).annotate(
            comment_count=Count('comments')
        ).order_by('-pub_date')
        
        paginator = Paginator(posts, 10)
        page_number = self.request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        context['page_obj'] = page_obj
        return context
    
def index(request):
    template = 'blog/index.html'
    
    post_list = Post.objects.filter(
        pub_date__lte=timezone.now(),
        is_published=True,
        category__is_published=True,
        author__isnull=False,
    ).exclude(
        author__username=''
    ).exclude(
        author__username__isnull=True
    ).annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date')
    
    paginator = Paginator(post_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'page_obj': page_obj}
    return render(request, template, context)

class PostUpdateView(UpdateView):
    model = Post
    fields = ['title', 'text', 'category', 'pub_date', 'is_published']
    template_name = 'blog/create.html'
    pk_url_kwarg = 'id'
    success_url = reverse_lazy('blog:index')

class PostDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Post
    template_name = 'blog/detail.html'
    pk_url_kwarg = 'post_id'
    context_object_name = 'post'

    def test_func(self):
        post = self.get_object()
        return self.request.user == post.author
    
    def get_success_url(self):
        return reverse_lazy('blog:profile', kwargs={'username': self.request.user.username})
    
    def get(self, request, *args, **kwargs):
        return self.delete(request, *args, **kwargs)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = CommentForm()
        context['comments'] = []
        return context

def post_detail(request, id):
    template = 'blog/detail.html'
    post = get_object_or_404(Post, pk=id)
    
    if post.pub_date > timezone.now() or post.is_published is False \
            or post.category.is_published is False:
        raise Http404('Публикация не найдена')
    
    all_comments = Comment.objects.filter(
        post=post,
        is_published=True
    ).select_related('author').order_by('created_at')
    
    paginator = Paginator(all_comments, 10)
    page_number = request.GET.get('page')
    comments = paginator.get_page(page_number)
    
    form = None
    if request.user.is_authenticated:
        form = CommentForm()
    
    context = {
        'post': post,
        'comments': comments,
        'form': form,
    }
    return render(request, template, context)

def category_posts(request, category_slug):
    template = 'blog/category.html'
    category = get_object_or_404(Category, slug=category_slug, is_published=True)
    
    post_list = Post.objects.filter(
        pub_date__lte=timezone.now(),
        is_published=True,
        category=category,
    ).order_by('-pub_date')
    
    paginator = Paginator(post_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {'category': category, 'page_obj': page_obj}
    return render(request, template, context)


class CommentCreateView(LoginRequiredMixin, CreateView):
    model = Comment
    form_class = CommentForm
    template_name = 'blog/comment_form.html'
    
    def form_valid(self, form):
        post = get_object_or_404(Post, id=self.kwargs['post_id'])
        form.instance.author = self.request.user
        form.instance.post = post
        return super().form_valid(form)
    
    def get_success_url(self):
        return reverse('blog:post_detail', kwargs={'id': self.kwargs['post_id']})
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['post'] = get_object_or_404(Post, id=self.kwargs['post_id'])
        return context

class CommentUpdateView(UpdateView):
    model = Comment
    fields = ['text']
    template_name = 'blog/comment.html'
    pk_url_kwarg = 'comment_id'
    context_object_name = 'comment'
    
    def get_success_url(self):
        return reverse('blog:post_detail', kwargs={'id': self.object.post.id})
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = CommentForm(instance=self.object)
        context['comments'] = []
        return context

class CommentDeleteView(DeleteView):
    model = Comment
    pk_url_kwarg = 'comment_id'
    context_object_name = 'comment'
    
    def get(self, request, *args, **kwargs):
        return self.delete(request, *args, **kwargs)
    
    def get_success_url(self):
        return reverse('blog:post_detail', kwargs={'id': self.get_object().post.id})
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = CommentForm()
        context['comments'] = []
        return context

class CommentListView(ListView):
    model = Comment
    template_name = 'blog/comment.html'
    context_object_name = 'comments'
    
    def get_queryset(self):
        self.post = get_object_or_404(Post, id=self.kwargs['post_id'])
        return Comment.objects.filter(
            post=self.post,
            is_published=True
        ).select_related('author')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['post'] = self.post
        return context