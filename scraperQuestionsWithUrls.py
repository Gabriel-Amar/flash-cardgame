import requests
from bs4 import BeautifulSoup
import re
import time
import json
import os
import sys
import io

# Force stdout to handle UTF-8 characters to prevent encoding errors on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)
sys.stdout.flush()


class ExamTopicsScraper:
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        }

    def extract_question_number_from_url(self, url):
        """Extract question number from URL using regex patterns"""
        try:
            # Pattern 1: question-1-discussion
            pattern1 = r"question-(\d+)-discussion"
            match1 = re.search(pattern1, url)
            if match1:
                return int(match1.group(1))

            # Pattern 2: question/1/
            pattern2 = r"question/(\d+)/"
            match2 = re.search(pattern2, url)
            if match2:
                return int(match2.group(1))

            # Pattern 3: question-1/
            pattern3 = r"question-(\d+)/"
            match3 = re.search(pattern3, url)
            if match3:
                return int(match3.group(1))

            print(f"⚠️  Could not extract question number from URL: {url}")
            return None

        except Exception as e:
            print(f"❌ Error extracting question number from {url}: {e}")
            return None

    def extract_comments(self, soup):
        """Extract all comments from the page including content, selected answer, and upvotes"""
        comments = []

        # Find all comment bodies
        comment_elements = soup.find_all("div", class_="comment-body")

        print(f"🔍 Found {len(comment_elements)} comment elements")

        for i, comment_element in enumerate(comment_elements):
            try:
                comment_data = {}

                # Extract selected answer if present
                selected_answer_elem = comment_element.find(
                    "div", class_="comment-selected-answers"
                )
                if selected_answer_elem:
                    # Extract the answer letter (A, B, C, D, etc.)
                    strong_elem = selected_answer_elem.find("strong")
                    if strong_elem:
                        comment_data["selected_answer"] = strong_elem.get_text(
                            strip=True
                        )
                        print(
                            f"  💡 Comment {i+1}: Selected answer = {comment_data['selected_answer']}"
                        )

                # Extract comment content
                comment_content_elem = comment_element.find(
                    "div", class_="comment-content"
                )
                if comment_content_elem:
                    comment_data["content"] = comment_content_elem.get_text(strip=True)
                    # For debugging: print first 50 chars of comment
                    preview = (
                        comment_data["content"][:50] + "..."
                        if len(comment_data["content"]) > 50
                        else comment_data["content"]
                    )
                    print(f"  💬 Comment {i+1}: {preview}")
                else:
                    comment_data["content"] = "No content"
                    print(f"  💬 Comment {i+1}: No content found")

                # Extract upvotes
                upvote_elem = comment_element.find("span", class_="upvote-count")
                if upvote_elem:
                    upvote_text = upvote_elem.get_text(strip=True)
                    try:
                        comment_data["upvotes"] = int(upvote_text)
                        print(f"  👍 Comment {i+1}: {comment_data['upvotes']} upvotes")
                    except ValueError:
                        comment_data["upvotes"] = 0
                        print(f"  👍 Comment {i+1}: Could not parse upvotes")
                else:
                    comment_data["upvotes"] = 0
                    print(f"  👍 Comment {i+1}: No upvotes found")

                comments.append(comment_data)

            except Exception as e:
                print(f"  ❌ Error extracting comment {i+1}: {e}")
                continue

        return comments

    def scrape_exam_question(self, url, expected_question_number=None):
        """Scrape question, options, correct answer, images, and comments from ExamTopics URL"""
        try:
            # If no expected question number provided, extract from URL
            if expected_question_number is None:
                expected_question_number = self.extract_question_number_from_url(url)

            print(f"🌐 Scraping URL: {url}")
            print(f"🔢 Expected question number: {expected_question_number}")

            # Send GET request to the URL
            response = requests.get(url, headers=self.headers)
            response.raise_for_status()

            # Parse HTML content
            soup = BeautifulSoup(response.content, "html.parser")

            # Extract question - get the entire card-text content
            question_element = soup.find("p", class_="card-text")

            question_text = ""
            image_urls = []

            if question_element:
                # Extract all text content
                question_text = question_element.get_text(strip=True)

                # Extract all image URLs from the question content
                images = question_element.find_all("img")
                for img in images:
                    src = img.get("src")
                    if src:
                        # Convert relative URLs to absolute URLs if needed
                        if src.startswith("//"):
                            src = "https:" + src
                        elif src.startswith("/"):
                            src = "https://www.examtopics.com" + src
                        image_urls.append(src)
                        print(f"📷 Found image: {src}")
            else:
                question_text = "Question not found"
                print("❌ Question element not found")

            # Extract options and correct answer
            choices_container = soup.find("div", class_="question-choices-container")
            options = []
            correct_answer = None

            if choices_container:
                choice_items = choices_container.find_all(
                    "li", class_="multi-choice-item"
                )
                print(f"📝 Found {len(choice_items)} choice items")

                for item in choice_items:
                    # Get the choice letter
                    letter_span = item.find("span", class_="multi-choice-letter")
                    letter = (
                        letter_span["data-choice-letter"]
                        if letter_span and letter_span.has_attr("data-choice-letter")
                        else ""
                    )

                    # Get the option text
                    option_text = item.get_text(strip=True)
                    # Remove the letter prefix (like "A. ") from the text
                    option_text = re.sub(r"^[A-Z]\.\s*", "", option_text)

                    # Check if this is the correct answer
                    if "correct-hidden" in item.get("class", []):
                        correct_answer = letter
                        print(f"✅ Found correct answer: {letter}")

                    options.append(f"{letter}. {option_text}")
            else:
                print("❌ Choices container not found")

            # Extract comments
            print(f"📝 Extracting comments...")
            comments = self.extract_comments(soup)
            print(f"✅ Extracted {len(comments)} comments")

            # Verify that we actually got the right question by checking the page title
            page_title = soup.find("title")
            title_text = page_title.get_text(strip=True) if page_title else ""

            # Check if the page title contains our expected question number
            if (
                expected_question_number
                and str(expected_question_number) not in title_text
            ):
                print(
                    f"⚠️  WARNING: Page title doesn't match expected question {expected_question_number}"
                )
                print(f"   Title: {title_text}")

            return {
                "url": url,
                "question": question_text,
                "options": options,
                "correct_answer": correct_answer,
                "image_urls": image_urls,  # Added image URLs
                "comments": comments,  # Added comments
                "page_title": title_text,
                "question_number": expected_question_number,
            }

        except requests.RequestException as e:
            print(f"❌ Error fetching the page {url}: {e}")
            return None
        except Exception as e:
            print(f"❌ Error parsing the page {url}: {e}")
            return None

    def scrape_from_url_list(self, url_list, delay=2):
        """Scrape questions from a provided list of URLs"""
        results = []
        total_urls = len(url_list)

        for i, url in enumerate(url_list, 1):
            print(f"\n{'='*50}")
            print(f"Processing URL {i}/{total_urls}...")
            print(f"{'='*50}")

            # Extract question number from URL for logging
            question_number = self.extract_question_number_from_url(url)

            # Scrape the question
            question_data = self.scrape_exam_question(url, question_number)

            if question_data and question_data["question"] != "Question not found":
                results.append(question_data)
                print(f"✅ Successfully scraped question {question_number}")
                if question_data["image_urls"]:
                    print(f"📷 Found {len(question_data['image_urls'])} images")
                if question_data["comments"]:
                    print(f"💬 Found {len(question_data['comments'])} comments")
            else:
                print(f"❌ Failed to scrape from URL: {url}")

            # Add delay between requests to be respectful
            if i < total_urls:
                print(f"⏳ Waiting {delay} seconds before next request...")
                time.sleep(delay)

        return results

    def save_to_txt(self, results, filename="exam_questions.txt"):
        """Save all scraped questions to a text file"""
        try:
            with open(filename, "w", encoding="utf-8") as file:
                file.write("EXAM CS0-003 QUESTIONS & ANSWERS\n")
                file.write("=" * 50 + "\n\n")

                for result in results:
                    question_num = result.get("question_number", "N/A")
                    file.write(f"QUESTION {question_num}:\n")
                    file.write(f"URL: {result['url']}\n")
                    file.write(result["question"] + "\n\n")

                    # Write image URLs if any
                    if result["image_urls"]:
                        file.write("IMAGES:\n")
                        for img_url in result["image_urls"]:
                            file.write(f"  {img_url}\n")
                        file.write("\n")

                    file.write("OPTIONS:\n")
                    for option in result["options"]:
                        file.write(option + "\n")

                    file.write(f"\nCORRECT ANSWER: {result['correct_answer']}\n")

                    # Write comments section
                    if result["comments"]:
                        file.write(f"\nCOMMENTS ({len(result['comments'])}):\n")
                        file.write("-" * 40 + "\n")

                        for i, comment in enumerate(result["comments"], 1):
                            file.write(f"Comment #{i}:\n")

                            # Write selected answer if present
                            if "selected_answer" in comment:
                                file.write(
                                    f"Selected Answer: {comment['selected_answer']}\n"
                                )

                            # Write comment content
                            file.write(f"Content: {comment['content']}\n")

                            # Write upvotes
                            file.write(f"Upvotes: {comment.get('upvotes', 0)}\n")
                            file.write("-" * 30 + "\n")

                    file.write("\n" + "=" * 80 + "\n\n")

            print(f"📁 All questions saved to {filename}")

        except Exception as e:
            print(f"Error saving to file: {e}")

    def save_to_json(self, results, filename="exam_questions.json"):
        """Save all scraped questions to a JSON file"""
        try:
            with open(filename, "w", encoding="utf-8") as file:
                json.dump(results, file, indent=2, ensure_ascii=False)
            print(f"📁 All questions saved to {filename}")
        except Exception as e:
            print(f"Error saving to JSON file: {e}")

    def download_images(self, results, download_folder="exam_images"):
        """Optional: Download all images to a local folder"""
        try:
            if not os.path.exists(download_folder):
                os.makedirs(download_folder)

            downloaded_count = 0
            for result in results:
                question_num = result.get("question_number", "unknown")

                for i, img_url in enumerate(result["image_urls"]):
                    try:
                        response = requests.get(img_url, headers=self.headers)
                        response.raise_for_status()

                        # Get file extension from URL or default to .png
                        file_extension = os.path.splitext(img_url)[1]
                        if not file_extension:
                            file_extension = ".png"

                        filename = f"q{question_num}_img{i+1}{file_extension}"
                        filepath = os.path.join(download_folder, filename)

                        with open(filepath, "wb") as f:
                            f.write(response.content)

                        downloaded_count += 1
                        print(f"📥 Downloaded image: {filename}")

                    except Exception as e:
                        print(f"❌ Error downloading image {img_url}: {e}")

            print(f"📁 Downloaded {downloaded_count} images to {download_folder}/")

        except Exception as e:
            print(f"Error creating download folder: {e}")


# Main execution
if __name__ == "__main__":
    # ===== CONFIGURATION =====
    URL_LIST = [
        "https://www.examtopics.com/discussions/comptia/view/155581-exam-pt0-002-topic-1-question-431-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155583-exam-pt0-002-topic-1-question-434-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155597-exam-pt0-002-topic-1-question-437-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155598-exam-pt0-002-topic-1-question-438-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155599-exam-pt0-002-topic-1-question-440-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/302564-exam-pt0-002-topic-1-question-451-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/302649-exam-pt0-002-topic-1-question-455-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155608-exam-pt0-002-topic-1-question-456-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/318573-exam-pt0-002-topic-1-question-458-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/319014-exam-pt0-002-topic-1-question-459-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/95756-exam-pt0-002-topic-1-question-1-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/85273-exam-pt0-002-topic-1-question-2-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/73361-exam-pt1-002-topic-1-question-36-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/95931-exam-pt0-002-topic-1-question-49-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/91301-exam-pt0-002-topic-1-question-73-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/85935-exam-pt0-002-topic-1-question-86-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/83788-exam-pt0-002-topic-1-question-88-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/98045-exam-pt0-002-topic-1-question-96-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/92253-exam-pt0-002-topic-1-question-102-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/135937-exam-pt0-002-topic-1-question-291-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/136852-exam-pt0-002-topic-1-question-303-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/135933-exam-pt0-002-topic-1-question-306-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/145380-exam-pt0-002-topic-1-question-312-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/135057-exam-pt0-002-topic-1-question-315-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/145359-exam-pt0-002-topic-1-question-331-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/156110-exam-pt0-002-topic-1-question-337-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/145374-exam-pt0-002-topic-1-question-355-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/151639-exam-pt0-002-topic-1-question-356-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/152435-exam-pt0-002-topic-1-question-358-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155275-exam-pt0-002-topic-1-question-370-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/151485-exam-pt0-002-topic-1-question-372-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/151436-exam-pt0-002-topic-1-question-381-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/152465-exam-pt0-002-topic-1-question-400-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/153173-exam-pt0-002-topic-1-question-405-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/156192-exam-pt0-002-topic-1-question-409-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/153182-exam-pt0-002-topic-1-question-410-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/153287-exam-pt0-002-topic-1-question-412-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/153289-exam-pt0-002-topic-1-question-413-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303202-exam-pt0-002-topic-1-question-415-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155571-exam-pt0-002-topic-1-question-421-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155572-exam-pt0-002-topic-1-question-422-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155573-exam-pt0-002-topic-1-question-424-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155575-exam-pt0-002-topic-1-question-426-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155611-exam-pt0-002-topic-1-question-460-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155613-exam-pt0-002-topic-1-question-462-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303885-exam-pt0-002-topic-1-question-471-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155614-exam-pt0-002-topic-1-question-472-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155615-exam-pt0-002-topic-1-question-474-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/302567-exam-pt0-002-topic-1-question-479-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303110-exam-pt0-002-topic-1-question-480-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/155617-exam-pt0-002-topic-1-question-482-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/304495-exam-pt0-002-topic-1-question-488-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303919-exam-pt0-002-topic-1-question-489-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303646-exam-pt0-002-topic-1-question-501-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/319431-exam-pt0-002-topic-1-question-505-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/319518-exam-pt0-002-topic-1-question-506-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/319439-exam-pt0-002-topic-1-question-507-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/318690-exam-pt0-002-topic-1-question-508-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/319429-exam-pt0-002-topic-1-question-509-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303656-exam-pt0-002-topic-1-question-510-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303657-exam-pt0-002-topic-1-question-511-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/169205-exam-pt0-002-topic-1-question-512-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303808-exam-pt0-002-topic-1-question-513-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/319430-exam-pt0-002-topic-1-question-514-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303661-exam-pt0-002-topic-1-question-515-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/319440-exam-pt0-002-topic-1-question-516-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/320822-exam-pt0-002-topic-1-question-518-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/318685-exam-pt0-002-topic-1-question-520-discussion/",
        "https://www.examtopics.com/discussions/comptia/view/303679-exam-pt0-002-topic-1-question-524-discussion/",
    ]

    DELAY_BETWEEN_REQUESTS = 3  # seconds
    DOWNLOAD_IMAGES = False  # Set to True if you want to download images locally
    # =========================

    # Initialize the scraper
    scraper = ExamTopicsScraper()

    total_urls = len(URL_LIST)

    print(f"🚀 Starting to scrape {total_urls} URLs...")
    print("📷 IMAGE SCRAPING: Enabled")
    print("💬 COMMENT SCRAPING: Enabled")

    results = scraper.scrape_from_url_list(
        url_list=URL_LIST, delay=DELAY_BETWEEN_REQUESTS
    )

    if results:
        print(f"\n🎉 Successfully scraped {len(results)} out of {total_urls} URLs!")

        # Count totals
        total_images = sum(len(result["image_urls"]) for result in results)
        total_comments = sum(len(result["comments"]) for result in results)
        print(f"📷 Total images found across all questions: {total_images}")
        print(f"💬 Total comments found across all questions: {total_comments}")

        # Save to text file
        scraper.save_to_txt(results, "exam_questions_from_urls.txt")

        # Also save to JSON for structured data
        scraper.save_to_json(results, "exam_questions_from_urls.json")

        # Download images if requested
        if DOWNLOAD_IMAGES and total_images > 0:
            print("\n📥 Downloading images...")
            scraper.download_images(results)

        # Print summary
        print("\n📊 SUMMARY:")
        success_rate = (len(results) / total_urls) * 100
        print(f"Success rate: {success_rate:.1f}%")
        print(f"Questions with images: {sum(1 for r in results if r['image_urls'])}")
        print(f"Questions with comments: {sum(1 for r in results if r['comments'])}")

        for result in results:
            q_num = result.get("question_number", "N/A")
            answer = result["correct_answer"]
            image_count = len(result["image_urls"])
            comment_count = len(result["comments"])
            question_preview = (
                result["question"][:80] + "..."
                if len(result["question"]) > 80
                else result["question"]
            )
            image_info = f" [{image_count} images]" if image_count > 0 else ""
            comment_info = f" [{comment_count} comments]" if comment_count > 0 else ""
            print(
                f"Question {q_num}: Answer {answer}{image_info}{comment_info} - {question_preview}"
            )
    else:
        print("❌ No questions were successfully scraped.")
