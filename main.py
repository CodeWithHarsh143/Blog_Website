from datetime import date
from flask import Flask, abort, render_template, redirect, url_for, flash
from flask_bootstrap import Bootstrap5
from flask_ckeditor import CKEditor
from flask_gravatar import Gravatar
from flask_login import UserMixin, login_user, LoginManager, current_user, logout_user , login_required
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import relationship, DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, Text, ForeignKey
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import smtplib
import os
from dotenv import load_dotenv
from datetime import date
# Import your forms from the forms.py
from forms import CreatePostForm
from forms import RegisterForm
from forms import LoginForm
from forms import CommentForm
from forms import ContactForm
from datetime import date
import resend
load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get("secret_key")
ckeditor = CKEditor(app)
Bootstrap5(app)
@app.context_processor
def inject_date():
    return {
        "date": date
    }

def author_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        post = db.get_or_404(BlogPost, kwargs["post_id"])

        if post.author_id != current_user.id:
            abort(403)

        return f(*args, **kwargs)
    return decorated
my_email = os.environ.get("email")
my_email_password = os.environ.get("password")
resend.api_key = os.environ.get("RESEND_API_KEY")
FROM_EMAIL = os.environ.get("FROM_EMAIL")
TO_EMAIL = os.environ.get("TO_EMAIL")
# TODO: Configure Flask-Login
# CREATE DATABASE
class Base(DeclarativeBase):
    pass
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DB_URI",
    "sqlite:///posts.db"
)
db = SQLAlchemy(model_class=Base)
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    # One user -> many posts
    posts: Mapped[list["BlogPost"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan"
    )

    # One user -> many comments
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="author",
        cascade="all, delete-orphan"
    )


class BlogPost(db.Model):
    __tablename__ = "blog_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    title: Mapped[str] = mapped_column(
        String(250),
        unique=True,
        nullable=False
    )

    subtitle: Mapped[str] = mapped_column(
        String(250),
        nullable=False
    )

    date: Mapped[str] = mapped_column(
        String(250),
        nullable=False
    )

    body: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    img_url: Mapped[str] = mapped_column(
        String(250),
        nullable=False
    )

    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    # Many posts -> one user
    author: Mapped["User"] = relationship(
        back_populates="posts"
    )

    # One post -> many comments
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan"
    )


class Comment(db.Model):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    text: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    post_id: Mapped[int] = mapped_column(
        ForeignKey("blog_posts.id"),
        nullable=False
    )

    # Many comments -> one user
    author: Mapped["User"] = relationship(
        back_populates="comments"
    )

    # Many comments -> one post
    post: Mapped["BlogPost"] = relationship(
        back_populates="comments"
    )


with app.app_context():
    db.create_all()


@app.route('/register',methods = ['GET','POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        name = (form.name.data or "").strip()
        email = (form.email.data or "").strip()
        password = form.password.data or ""
        safe_password  = generate_password_hash(
            password = password,
            method="scrypt",
            salt_length=16
        )
        user = User.query.filter_by(email = email).first()
        if user:
            flash("Sorry, this Email is alredy registered","danger")
            return redirect(url_for('register'))
        else:
            new_user = User(
                email = email,
                name = name,
                password = safe_password
            )
            db.session.add(new_user)
            db.session.commit()
            return redirect(url_for('login'))
    return render_template("register.html",form = form)


@app.route('/login',methods = ['GET','POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        email = (form.email.data or "").strip()
        password = form.password.data or ""
        user = User.query.filter_by(email = email).first()
        if not user or not check_password_hash(user.password , password):
            flash("Invalid email and password or Your not registered", "danger")
            return redirect(url_for('login'))
        else:
            login_user(user)
            return redirect(url_for('get_all_posts'))
    return render_template("login.html",form = form)


@app.route('/logout')
def logout():
    logout_user()
    flash("You have been Logout","info")
    return redirect(url_for('get_all_posts'))


@app.route('/')
def get_all_posts():
    result = db.session.execute(db.select(BlogPost))
    posts = result.scalars().all()
    return render_template("index.html", all_posts=posts)


@app.route("/post/<int:post_id>" , methods = ["GET","POST"])
def show_post(post_id):
    requested_post = db.get_or_404(BlogPost, post_id)
    form = CommentForm()
    if form.validate_on_submit():
        if not current_user.is_authenticated:
            flash("Sorry, you have to login first" , "info")
            return redirect(url_for("login"))
        new_comment  = Comment(
            text = form.comment.data or "",
            author = current_user,
            post = requested_post
        )
        db.session.add(new_comment)
        db.session.commit()
        return redirect(url_for('show_post', post_id = post_id))
    return render_template("post.html", post=requested_post , comment_form = form ,current_user = current_user)


@app.route("/new-post", methods=["GET", "POST"])
def add_new_post():
    if not current_user.is_authenticated:
        flash("Sorry, you have to login first" , "info")
        return redirect(url_for('login'))
    form = CreatePostForm()
    if form.validate_on_submit():
        new_post = BlogPost(
            title=form.title.data,
            subtitle=form.subtitle.data,
            body=form.body.data,
            img_url=form.img_url.data,
            date=date.today().strftime("%B %d, %Y"),
            author = current_user
        )
        db.session.add(new_post)
        db.session.commit()
        return redirect(url_for("get_all_posts"))
    return render_template("make-post.html", form=form)


@app.route("/edit-post/<int:post_id>", methods=["GET", "POST"])
@login_required
@author_required
def edit_post(post_id):
    post = db.get_or_404(BlogPost, post_id)
    edit_form = CreatePostForm(
        title=post.title,
        subtitle=post.subtitle,
        img_url=post.img_url,
        body=post.body
    )
    if edit_form.validate_on_submit():
        post.title = edit_form.title.data
        post.subtitle = edit_form.subtitle.data
        post.img_url = edit_form.img_url.data
        post.body = edit_form.body.data
        db.session.commit()
        return redirect(url_for("show_post", post_id=post.id))
    return render_template("make-post.html", form=edit_form, is_edit=True)


@app.route("/delete/<int:post_id>")
@login_required
@author_required
def delete_post(post_id):
    if(not current_user.is_authenticated):
        flash("Sorry you have to login first" , "info")
        return redirect(url_for('login'))
    try:
      post_to_delete = db.get_or_404(BlogPost, post_id)
      db.session.delete(post_to_delete)
      db.session.commit()
      flash("Your post is deleted","success")
    except Exception as e:
      print(e)
      flash("Your post is not deleted,Please try agian","alert")
    return redirect(url_for('get_all_posts'))


@app.route("/about")
def about():
    return render_template("about.html")
@app.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()

    if form.validate_on_submit():

        html = f"""
        <!DOCTYPE html>
        <html>

        <body style="margin:0;padding:0;background:#f5f5f5;font-family:Arial,sans-serif;">

        <div style="max-width:650px;margin:40px auto;background:white;
                    border-radius:12px;overflow:hidden;
                    box-shadow:0 0 20px rgba(0,0,0,0.08);">

            <div style="background:#0d6efd;padding:30px;text-align:center;color:white;">
                <h1 style="margin:0;">📩 Blog Bazar</h1>
                <p style="margin-top:10px;font-size:16px;">
                    New Contact Form Submission
                </p>
            </div>

            <div style="padding:35px;">

                <table style="width:100%;border-collapse:collapse;font-size:16px;">

                    <tr>
                        <td style="padding:10px;font-weight:bold;width:120px;">
                            👤 Name
                        </td>

                        <td style="padding:10px;">
                            {form.name.data}
                        </td>
                    </tr>

                    <tr style="background:#f8f9fa;">
                        <td style="padding:10px;font-weight:bold;">
                            📧 Email
                        </td>

                        <td style="padding:10px;">
                            {form.email.data}
                        </td>
                    </tr>

                    <tr>
                        <td style="padding:10px;font-weight:bold;">
                            📱 Phone
                        </td>

                        <td style="padding:10px;">
                            {form.number.data}
                        </td>
                    </tr>

                </table>

                <hr style="margin:30px 0;">

                <h2 style="color:#333;">Message</h2>

                <div style="
                    background:#fafafa;
                    padding:20px;
                    border-left:5px solid #0d6efd;
                    border-radius:8px;
                    white-space:pre-wrap;
                    line-height:1.7;
                    color:#444;
                ">
                    {form.message.data}
                </div>

            </div>

            <div style="
                background:#f8f9fa;
                text-align:center;
                padding:20px;
                color:#777;
                font-size:14px;
            ">

                Sent from <b>Blog Bazar Contact Form</b>

            </div>

        </div>

        </body>
        </html>
        """

        try:

            resend.Emails.send({
                "from": f"Blog Bazar <{FROM_EMAIL}>",
                "to": [TO_EMAIL],
                "subject": f"📩 New Contact Message from {form.name.data}",
                "html": html
            })

            flash("Message sent successfully!", "success")
            return redirect(url_for("contact"))


        except Exception as e:
            print(e)
            flash("Unable to send message. Please try again later.", "danger")

    return render_template("contact.html", form=form)

@app.route("/delete/ <int:comment_id>")
def delete_comment(comment_id):
  try:
    comments = db.get_or_404(Comment , comment_id)
    db.session.delete(comments)
    db.session.commit()
    flash("Your comment is deleted" , "success")
  except Exception as e:
    print(e)
    flash("Unable to delete comment,Please try again","danger")
  return redirect(url_for('show_post',post_id = comments.post_id))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

if __name__ == "__main__":
    app.run(debug=False, port=5002)
