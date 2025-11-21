import json
from pathlib import Path
from typing import List, Dict, Optional
from backend.rag.vector_store import VectorStore


class FAQRAG:
    def __init__(self, clinic_info_path: str = "./data/clinic_info.json"):
        self.vector_store = VectorStore()
        self.clinic_info_path = Path(clinic_info_path)
        self.clinic_info = self._load_clinic_info()

        # Initialize vector store if empty
        if self.vector_store.count() == 0:
            self._initialize_vector_store()

    def _load_clinic_info(self) -> Dict:
        with open(self.clinic_info_path, 'r') as f:
            return json.load(f)

    def _initialize_vector_store(self):
        documents = []
        metadatas = []
        ids = []

        doc_id = 0

        # Add clinic details
        clinic_details = self.clinic_info.get('clinic_details', {})

        # Location and directions
        doc = f"Clinic Name: {clinic_details.get('name', '')}\n"
        doc += f"Address: {clinic_details.get('address', '')}\n"
        doc += f"Phone: {clinic_details.get('phone', '')}\n"
        doc += f"Email: {clinic_details.get('email', '')}\n"
        doc += f"Directions: {clinic_details.get('directions', '')}"

        documents.append(doc)
        metadatas.append({"category": "clinic_details", "type": "location"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        # Hours of operation
        hours = clinic_details.get('hours', {})
        hours_doc = "Hours of Operation:\n"
        for day, time in hours.items():
            hours_doc += f"{day.capitalize()}: {time}\n"

        documents.append(hours_doc)
        metadatas.append({"category": "clinic_details", "type": "hours"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        # Parking
        parking_doc = f"Parking Information: {clinic_details.get('parking', '')}"
        documents.append(parking_doc)
        metadatas.append({"category": "clinic_details", "type": "parking"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        # Insurance and billing
        insurance_billing = self.clinic_info.get('insurance_billing', {})

        insurance_doc = "Accepted Insurance Providers:\n"
        insurance_doc += "\n".join(insurance_billing.get('accepted_insurance', []))
        documents.append(insurance_doc)
        metadatas.append({"category": "insurance", "type": "providers"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        payment_doc = "Payment Methods:\n"
        payment_doc += "\n".join(insurance_billing.get('payment_methods', []))
        documents.append(payment_doc)
        metadatas.append({"category": "billing", "type": "payment"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        billing_doc = "Billing Policies:\n"
        billing_doc += "\n".join(insurance_billing.get('billing_policies', []))
        documents.append(billing_doc)
        metadatas.append({"category": "billing", "type": "policies"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        # Visit preparation
        visit_prep = self.clinic_info.get('visit_preparation', {})

        first_visit_doc = "Documents Required for First Visit:\n"
        first_visit_doc += "\n".join(visit_prep.get('first_visit_documents', []))
        documents.append(first_visit_doc)
        metadatas.append({"category": "visit_prep", "type": "first_visit"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        bring_doc = "What to Bring to Your Appointment:\n"
        bring_doc += "\n".join(visit_prep.get('what_to_bring', []))
        documents.append(bring_doc)
        metadatas.append({"category": "visit_prep", "type": "what_to_bring"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        procedures_doc = "First Visit Procedures:\n"
        procedures_doc += "\n".join(visit_prep.get('first_visit_procedures', []))
        documents.append(procedures_doc)
        metadatas.append({"category": "visit_prep", "type": "procedures"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        # Policies
        policies = self.clinic_info.get('policies', {})

        cancel_doc = "Cancellation Policy:\n"
        cancel_doc += "\n".join(policies.get('cancellation_policy', []))
        documents.append(cancel_doc)
        metadatas.append({"category": "policies", "type": "cancellation"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        late_doc = "Late Arrival Policy:\n"
        late_doc += "\n".join(policies.get('late_arrival_policy', []))
        documents.append(late_doc)
        metadatas.append({"category": "policies", "type": "late_arrival"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        covid_doc = "COVID-19 Protocols:\n"
        covid_doc += "\n".join(policies.get('covid19_protocols', []))
        documents.append(covid_doc)
        metadatas.append({"category": "policies", "type": "covid19"})
        ids.append(f"doc_{doc_id}")
        doc_id += 1

        # Appointment types
        appt_types = self.clinic_info.get('appointment_types', {})
        for appt_type, details in appt_types.items():
            appt_doc = f"{appt_type.replace('_', ' ').title()}:\n"
            appt_doc += f"Duration: {details.get('duration')} minutes\n"
            appt_doc += f"Description: {details.get('description')}\n"
            appt_doc += f"Preparation: {details.get('preparation')}"

            documents.append(appt_doc)
            metadatas.append({"category": "appointment_types", "type": appt_type})
            ids.append(f"doc_{doc_id}")
            doc_id += 1

        # FAQs
        faqs = self.clinic_info.get('faqs', [])
        for i, faq in enumerate(faqs):
            faq_doc = f"Q: {faq.get('question')}\nA: {faq.get('answer')}"
            documents.append(faq_doc)
            metadatas.append({"category": "faq", "type": "general"})
            ids.append(f"doc_{doc_id}")
            doc_id += 1

        # Add all documents to vector store
        self.vector_store.add_documents(documents, metadatas, ids)

    def query(self, question: str, n_results: int = 3) -> List[Dict]:
        results = self.vector_store.query(question, n_results)

        # Format results
        formatted_results = []
        if results['documents'] and len(results['documents'][0]) > 0:
            for i in range(len(results['documents'][0])):
                formatted_results.append({
                    'content': results['documents'][0][i],
                    'metadata': results['metadatas'][0][i],
                    'distance': results['distances'][0][i] if 'distances' in results else None
                })

        return formatted_results

    def get_clinic_info(self, category: Optional[str] = None) -> Dict:
        if category:
            return self.clinic_info.get(category, {})
        return self.clinic_info