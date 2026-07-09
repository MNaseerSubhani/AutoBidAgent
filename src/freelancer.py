from freelancersdk.session import Session
from freelancersdk.resources.projects.projects import get_project_by_id
from freelancersdk.resources.projects.helpers import (
    create_get_projects_project_details_object,
    create_get_projects_user_details_object,
)
from freelancersdk.resources.projects import place_project_bid
from freelancersdk.resources.users import get_self_user_id
from freelancersdk.exceptions import BidNotPlacedException, ProjectsNotFoundException
from configs.config import *
from configs.runtime_settings import default_settings, load_settings
from src.browser_scraper import scrape_projects_from_chrome
import time


class FreeLancer:
    def __init__(self, api_key):
        self.session = Session(oauth_token=api_key)

    def get_project(self, search_url: str = None):
        """
        Fetch projects from the logged-in Chrome search page, then enrich each
        hit via the Freelancer API for accurate budget/country/timestamps.
        """
        search_url = (search_url or SEARCH_URL or "").strip()
        if not search_url:
            raise ValueError("SEARCH_URL is not configured")

        try:
            scraped = scrape_projects_from_chrome(
                search_url,
                cdp_url=CHROME_CDP_URL,
                limit=LIMIT,
                timeout_ms=BROWSER_SEARCH_TIMEOUT_MS,
            )

        except Exception as e:
            print(f"Browser search failed: {e}")
            return []

        if not scraped:
            print("Browser search returned no projects. Check SEARCH_URL and Chrome login.")
            return []

        enriched = []
        for stub in scraped:
            pid = stub.get("id")
            
            if not pid:
                continue
            detail = self.get_project_by_id(int(pid))
            if detail:
                enriched.append(detail)
            else:
                enriched.append(stub)
        
        

        return self.filter_projects(enriched)

    def filter_projects(self, projects):
        """
        Filters projects and converts them into DB-ready dicts.
        """
        filtered = []
        now = int(time.time())
        project_age_h = PROJECT_AGE
        cutoff = now - (project_age_h * 3600)

        
        for proj in projects:
            title = proj.get("title") or ""
            
            
            
            if not title.strip():
                continue

            project_id = proj.get("id")
            description = proj.get("description") or ""
            status = proj.get("status") or ""
            is_active = status.lower() in ["active", "open", "pending", "bidding", ""]

            curr = proj.get("currency") or {}
            budget = proj.get("budget") or {}
            budget_amount = budget.get("maximum") or 0
            budget_min = budget.get("minimum") or 0
            budget_max = budget.get("maximum") or 0
            currency = (curr.get("code") or "").upper()

           

            client_country = (curr.get("country") or "").upper()

            bid_stats = proj.get("bid_stats") or {}
            bid_count = bid_stats.get("bid_count") or 0

            submit_time = (
                proj.get("time_submitted")
                or proj.get("submitdate")
                or proj.get("submit_date")
                or proj.get("date_created")
                or proj.get("time_updated")
                or 0
            )
            if submit_time > 1_000_000_000_000:
                submit_time = submit_time // 1000

            is_recent = submit_time >= cutoff if submit_time else True
            max_bids = MAX_BID_ON_PROJECT
           

            if (
                currency in ALLOWED_CURR
                and client_country in ALLOWED_CONT
                and is_recent
                and is_active
                and bid_count <= max_bids
            ):
             
                seo = proj.get("seo_url") or ""
                url = seo if seo.startswith("http") else f"https://www.freelancer.com/projects/{project_id}"
                filtered.append(
                    {
                        "project_id": project_id,
                        "title": title,
                        "description": description,
                        "currency": currency,
                        "budget_amount": budget_amount,
                        "budget_minimum": budget_min,
                        "budget_maximum": budget_max,
                        "status": status,
                        "time_submitted": submit_time,
                        "client_country": client_country,
                        "url": url,
                        "raw_data": proj,
                    }
                )

        return filtered

    def get_project_by_id(self, project_id):
        project_details = create_get_projects_project_details_object(full_description=True)
        user_details = create_get_projects_user_details_object(basic=True)

        try:
            return get_project_by_id(self.session, project_id, project_details, user_details)
        except ProjectsNotFoundException as e:
            print("Error message: {}".format(e.message))
            print("Server response: {}".format(e.error_code))
            return None

    def generate_bid_amount(self, project):
        settings = load_settings()
        defaults = default_settings()
        bid_multiplier = float(
            settings.get("bid_multiplier", defaults["bid_multiplier"])
        )
        bids_amount_max = project.get("budget_maximum") or 0
        amount = int(bids_amount_max * bid_multiplier)
        return max(MIN_BID_AMOUNT, amount)

    def place_bid(self, project, amount, proposal):
        project_id = project["project_id"]
        my_user_id = get_self_user_id(self.session)
        bid_data = {
            "project_id": int(project_id),
            "bidder_id": my_user_id,
            "amount": amount,
            "period": 7,
            "milestone_percentage": 100,
            "description": proposal,
        }

        try:
            resp = place_project_bid(self.session, **bid_data)
            if resp is None:
                return {"success": False, "error": "Freelancer API returned empty response"}
            return {"success": True, "response": resp}
        except BidNotPlacedException as e:
            print(("Error message: %s" % e))
            print(("Error code: %s" % e.error_code))
            return {
                "success": False,
                "error": str(e) or "BidNotPlacedException",
                "error_code": getattr(e, "error_code", None),
            }
        except Exception as e:
            return {"success": False, "error": repr(e)}
