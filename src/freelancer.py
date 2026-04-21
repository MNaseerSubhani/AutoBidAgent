from freelancersdk.session import Session
from freelancersdk.resources.projects import search_projects
from freelancersdk.resources.projects.helpers import (
    create_search_projects_filter
)

from freelancersdk.resources.projects.projects import (
    get_projects, get_project_by_id
)
from freelancersdk.resources.projects.helpers import (
    create_get_projects_object, create_get_projects_project_details_object,
    create_get_projects_user_details_object
)

from freelancersdk.resources.projects import place_project_bid
from freelancersdk.session import Session
from freelancersdk.resources.users \
    import get_self_user_id
from freelancersdk.exceptions import BidNotPlacedException
import os

from freelancersdk.resources.projects import get_projects
from freelancersdk.resources.projects.projects import get_bids
from freelancersdk.exceptions import ProjectsNotFoundException
from configs.config import *
import time


class FreeLancer:
    def __init__(self, api_key):
        self.session = Session(oauth_token=api_key)
     
    def get_project(self, query: str = None):
        query = (query or SEARCH_QUERY or "").strip()
        if not query:
            query = "python"
        search_filter = create_search_projects_filter(
            sort_field= 'time_updated',        # sort jobs by descending order            
            min_avg_price=MIN_PRICE,                 # only show jobs with in price of 100 USD
            project_types='fixed',             # only show jobs that has fixed budget, exclude hourly projects
            or_search_query= True,
            languages=['en'],
        )
        try:
            p = search_projects(
                self.session,
                query=query,
                search_filter=search_filter,
                limit=LIMIT,
            )

        except ProjectsNotFoundException as e:
            print('Error message: {}'.format(e.message))
            print('Server response: {}'.format(e.error_code))
            return None
        else:
            
   
            return self.filter_projects(p["projects"])

    def filter_projects(self, projects):
        """
        Filters projects from SDK and converts them into DB-ready dicts
        """
        filtered = []
        now = int(time.time())
        project_age_h = PROJECT_AGE
        five_hours_ago = now - (project_age_h * 3600)

        for proj in projects:
            title = proj.get('title') or ''
            
            if not title.strip():
                continue
         
            # Project basic info
            project_id = proj.get('id')
            description = proj.get('description') or ''
            status = proj.get('status') or ''
            is_active = status.lower() in ['active', 'open', 'pending', 'bidding', '']

            # Budget info
            curr = proj.get('currency') or {}
            budget = proj.get('budget') 
            budget_amount = budget.get('maximum') or 0
            budget_min = budget.get('minimum') or 0
            budget_max = budget.get('maximum') or 0
            currency = (curr.get('code') or '').upper()

            # Client info
            client_country = (curr.get('country') or '').upper().strip()

        
            # Bid info
            bid_stats = proj.get('bid_stats') or {}
            bid_count = bid_stats.get('bid_count') or 0

            # Time submitted
            submit_time = proj.get('time_submitted') or proj.get('submit_date') or \
                        proj.get('date_created') or proj.get('time_updated') or 0
            if submit_time > 1_000_000_000_000:  # ms → s
                submit_time = submit_time // 1000

            is_recent = submit_time >= five_hours_ago
        
            # Apply your filter conditions
            max_bids = MAX_BID_ON_PROJECT
            
            if currency in ALLOWED_CURR and client_country  in ALLOWED_CONT and is_recent and is_active and bid_count <= max_bids:
   
                db_ready = {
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
                    "url": f'https://www.freelancer.com/projects/{project_id}',
                    "raw_data": proj
                }
                filtered.append(db_ready)

        return filtered
   
    


    def get_project_by_id(self, project_id):

        project_details = create_get_projects_project_details_object(
            full_description=True
        )
        user_details = create_get_projects_user_details_object(
            basic=True
        )

        try:
            p = get_project_by_id(self.session, project_id, project_details, user_details)
        except ProjectsNotFoundException as e:
            print('Error message: {}'.format(e.message))
            print('Server response: {}'.format(e.error_code))
            return None
        else:
            return p

    def generate_bid_amount(self,project):

        bids_amount_max = project.get("budget_maximum")

        # simple strategy
        return int(bids_amount_max * 0.9)


    def place_bid(self, project, amount, proposal):

        project_id = project['project_id']
        my_user_id = get_self_user_id(self.session)
        bid_data = {
            'project_id': int(project_id),
            'bidder_id': my_user_id,
            'amount': amount,
            'period': 7,
            'milestone_percentage': 100,
            'description': proposal,
        }

        try:
            resp = place_project_bid(self.session, **bid_data)
            if resp is None:
                return {"success": False, "error": "Freelancer API returned empty response"}
            return {"success": True, "response": resp}
        except BidNotPlacedException as e:
            print(('Error message: %s' % e))
            print(('Error code: %s' % e.error_code))
            return {
                "success": False,
                "error": str(e) or "BidNotPlacedException",
                "error_code": getattr(e, "error_code", None),
            }
        except Exception as e:
            return {"success": False, "error": repr(e)}

    


