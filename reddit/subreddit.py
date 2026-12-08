import os
import re

import praw
from praw.models import MoreComments
from prawcore.exceptions import ResponseException

from utils import settings
from utils.console import print_step, print_substep
from utils.posttextparser import posttextparser
from utils.subreddit import _contains_blocked_words, get_subreddit_undone
from utils.videos import check_done
from utils.voice import sanitize_text



def _combined_story(reddit, links: str) -> dict:
    """Several posts (e.g. Part 1, Part 2, Update) -> one long story video, read in the given order."""
    refs = [x for x in re.split(r"[\s,]+", links.strip()) if x]
    subs = [reddit.submission(url=x) if "://" in x else reddit.submission(id=x) for x in refs]
    first = subs[0]
    clean = re.sub(r"\s*[\(\[]?\b(part|pt\.?)\s*\d+\b[\)\]]?", "", first.title, flags=re.I).strip(" -:|")
    title = f"{clean} [Full Story]" if len(subs) > 1 else first.title
    chunks = []
    for i, sub in enumerate(subs):
        print_substep(f"Part {i + 1}: {sub.title} ({len(sub.selftext)} chars)", style="bold blue")
        if i > 0:
            chunks.append(f"Part {i + 1}.")
        chunks += posttextparser(sub.selftext) if settings.config["settings"]["storymodemethod"] == 1 else [sub.selftext]
    if settings.config["settings"]["storymodemethod"] != 1:
        chunks = "\n\n".join(chunks)
    urls = [f"https://www.reddit.com{sub.permalink}" for sub in subs]
    return {
        "thread_url": urls[0],
        "post_url": urls[0],
        "post_urls": urls,
        "subreddit": str(first.subreddit),
        "thread_title": title,
        "thread_id": ("full_" if len(subs) > 1 else "") + "_".join(sub.id for sub in subs),
        "is_nsfw": any(sub.over_18 for sub in subs),
        "comments": [],
        "thread_post": chunks,
    }


def get_subreddit_threads(POST_ID: str):
    """
    Returns a list of threads from the AskReddit subreddit.
    """

    print_substep("Logging into Reddit.")

    content = {}
    creds = settings.config["reddit"]["creds"]
    username = str(creds.get("username") or "")
    if username.casefold().startswith("u/"):
        username = username[2:]
    kwargs = dict(
        client_id=creds["client_id"],
        client_secret=creds["client_secret"],
        user_agent=f"python:reddit-story-video:v1.0 (by u/{username or 'anon'})",
        check_for_async=False,
    )
    if username and creds.get("password"):  # full login; otherwise read-only app auth
        passkey = creds["password"]
        if creds.get("2fa"):
            print("\nEnter your two-factor authentication code from your authenticator app.\n")
            passkey = f"{passkey}:{input('> ')}"
        kwargs.update(username=username, password=passkey)
    try:
        reddit = praw.Reddit(**kwargs)
        reddit.read_only = "username" not in kwargs
    except ResponseException as e:
        if e.response.status_code == 401:
            print("Invalid credentials - please check them in config.toml")
        raise

    # Manual run with post links (workflow input "post_links"): one video from those posts, in order.
    if os.environ.get("COMBINE_POSTS", "").strip():
        return _combined_story(reddit, os.environ["COMBINE_POSTS"])

    # Ask user for subreddit input
    print_step("Getting subreddit threads...")
    similarity_score = 0
    if not settings.config["reddit"]["thread"][
        "subreddit"
    ]:  # note to user. you can have multiple subreddits via reddit.subreddit("redditdev+learnpython")
        try:
            subreddit = reddit.subreddit(
                re.sub(r"r\/", "", input("What subreddit would you like to pull from? "))
                # removes the r/ from the input
            )
        except ValueError:
            subreddit = reddit.subreddit("askreddit")
            print_substep("Subreddit not defined. Using AskReddit.")
    else:
        sub = settings.config["reddit"]["thread"]["subreddit"]
        print_substep(f"Using subreddit: r/{sub} from TOML config")
        subreddit_choice = sub
        if str(subreddit_choice).casefold().startswith("r/"):  # removes the r/ from the input
            subreddit_choice = subreddit_choice[2:]
        subreddit = reddit.subreddit(subreddit_choice)

    if POST_ID:  # would only be called if there are multiple queued posts
        submission = reddit.submission(id=POST_ID)

    elif (
        settings.config["reddit"]["thread"]["post_id"]
        and len(str(settings.config["reddit"]["thread"]["post_id"]).split("+")) == 1
    ):
        submission = reddit.submission(id=settings.config["reddit"]["thread"]["post_id"])
    elif settings.config["ai"]["ai_similarity_enabled"]:  # ai sorting based on comparison
        threads = subreddit.hot(limit=50)
        keywords = settings.config["ai"]["ai_similarity_keywords"].split(",")
        keywords = [keyword.strip() for keyword in keywords]
        # Reformat the keywords for printing
        keywords_print = ", ".join(keywords)
        print(f"Sorting threads by similarity to the given keywords: {keywords_print}")
        from utils.ai_methods import sort_by_similarity  # lazy: needs torch

        threads, similarity_scores = sort_by_similarity(threads, keywords)
        submission, similarity_score = get_subreddit_undone(
            threads, subreddit, similarity_scores=similarity_scores
        )
    else:
        threads = subreddit.hot(limit=100)  # wider pool: many story posts exceed max length
        submission = get_subreddit_undone(threads, subreddit)

    if submission is None:
        return get_subreddit_threads(POST_ID)  # submission already done. rerun

    elif not submission.num_comments and settings.config["settings"]["storymode"] == "false":
        print_substep("No comments found. Skipping.")
        exit()

    submission = check_done(submission)  # double-checking

    upvotes = submission.score
    ratio = submission.upvote_ratio * 100
    num_comments = submission.num_comments
    threadurl = f"https://new.reddit.com/{submission.permalink}"

    print_substep(f"Video will be: {submission.title} :thumbsup:", style="bold green")
    print_substep(f"Thread url is: {threadurl} :thumbsup:", style="bold green")
    print_substep(f"Thread has {upvotes} upvotes", style="bold blue")
    print_substep(f"Thread has a upvote ratio of {ratio}%", style="bold blue")
    print_substep(f"Thread has {num_comments} comments", style="bold blue")
    if similarity_score:
        print_substep(
            f"Thread has a similarity score up to {round(similarity_score * 100)}%",
            style="bold blue",
        )

    content["thread_url"] = threadurl
    content["thread_title"] = submission.title
    content["thread_id"] = submission.id
    content["subreddit"] = str(submission.subreddit)
    content["post_url"] = f"https://www.reddit.com{submission.permalink}"
    content["is_nsfw"] = submission.over_18
    content["comments"] = []
    if settings.config["settings"]["storymode"]:
        if settings.config["settings"]["storymodemethod"] == 1:
            content["thread_post"] = posttextparser(submission.selftext)
        else:
            content["thread_post"] = submission.selftext
    else:
        for top_level_comment in submission.comments:
            if isinstance(top_level_comment, MoreComments):
                continue

            if top_level_comment.body in ["[removed]", "[deleted]"]:
                continue  # # see https://github.com/JasonLovesDoggo/RedditVideoMakerBot/issues/78
            if _contains_blocked_words(top_level_comment.body):
                continue
            if not top_level_comment.stickied:
                sanitised = sanitize_text(top_level_comment.body)
                if not sanitised or sanitised == " ":
                    continue
                if len(top_level_comment.body) <= int(
                    settings.config["reddit"]["thread"]["max_comment_length"]
                ):
                    if len(top_level_comment.body) >= int(
                        settings.config["reddit"]["thread"]["min_comment_length"]
                    ):
                        if (
                            top_level_comment.author is not None
                            and sanitize_text(top_level_comment.body) is not None
                        ):  # if errors occur with this change to if not.
                            content["comments"].append(
                                {
                                    "comment_body": top_level_comment.body,
                                    "comment_url": top_level_comment.permalink,
                                    "comment_id": top_level_comment.id,
                                }
                            )

    print_substep("Received subreddit threads Successfully.", style="bold green")
    return content
