import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Plus, X } from "lucide-react";
import type { Brand } from "@shared/index";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiClient, formatCurrency } from "../lib/api";

export function BrandsPage() {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<Brand | null>(null);
  const [modalOpen, setModalOpen] = useState(false);

  const [name, setName] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [agencyName, setAgencyName] = useState("");
  const [agencyNumber, setAgencyNumber] = useState("");
  const [category, setCategory] = useState("Creator SaaS");

  const brandsQuery = useQuery({
    queryKey: ["brands"],
    queryFn: () => apiClient.listBrands(),
  });

  const openCreate = () => {
    setEditing(null);
    setName("");
    setContactName("");
    setContactEmail("");
    setAgencyName("");
    setAgencyNumber("");
    setCategory("Creator SaaS");
    setModalOpen(true);
  };

  const openEdit = (b: Brand) => {
    setEditing(b);
    setName(b.name);
    setContactName(b.contact_name);
    setContactEmail(b.contact_email);
    setAgencyName(b.agency_name);
    setAgencyNumber(b.agency_number);
    setCategory(b.category);
    setModalOpen(true);
  };

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = {
        name,
        contact_name: contactName,
        contact_email: contactEmail,
        agency_name: agencyName,
        agency_number: agencyNumber,
        category,
      };
      return editing ? apiClient.updateBrand(editing.id, payload) : apiClient.createBrand(payload);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["brands"] });
      setModalOpen(false);
    },
  });

  const brands = brandsQuery.data || [];

  return (
    <div className="stack" style={{ gap: 22 }}>
      <div className="between">
        <div>
          <div className="eyebrow">Partners &amp; agencies</div>
          <h1>Brands directory.</h1>
        </div>
        <div className="actions">
          <Link to="/deals" className="ghost">
            <ArrowLeft size={14} /> Cash &amp; deals
          </Link>
          <button type="button" className="btn a" onClick={openCreate}>
            <Plus size={14} /> Add brand
          </button>
        </div>
      </div>

      {brandsQuery.isLoading ? (
        <LoadingState label="Loading brands..." />
      ) : brandsQuery.isError ? (
        <ErrorState
          message={brandsQuery.error instanceof Error ? brandsQuery.error.message : "Failed to load brands"}
          onRetry={() => brandsQuery.refetch()}
        />
      ) : brands.length === 0 ? (
        <EmptyState
          title="No brands added yet"
          description="Add a sponsor brand and agency contact to link deals and dispatch payment reminders."
          action={
            <button type="button" className="btn a" onClick={openCreate}>
              Add first brand
            </button>
          }
        />
      ) : (
        <div className="grid-2">
          {brands.map((b) => (
            <section key={b.id} className="bento-card stack" style={{ gap: 10 }}>
              <div className="between">
                <div>
                  <h3 className="serif">{b.name}</h3>
                  <div className="micro">{b.category}</div>
                </div>
                <button type="button" className="ghost" style={{ minHeight: 32 }} onClick={() => openEdit(b)}>
                  Edit
                </button>
              </div>
              <div className="mute" style={{ fontSize: "13px" }}>
                <div>
                  Contact: {b.contact_name || "—"} ({b.contact_email || "no email"})
                </div>
                <div>
                  Agency: {b.agency_name || "Direct"} {b.agency_number ? `· ${b.agency_number}` : ""}
                </div>
              </div>
              <div className="between" style={{ paddingTop: 10, borderTop: "1px solid var(--line)" }}>
                <span className="mute">{b.total_deals} deal(s)</span>
                <span className="num" style={{ fontSize: 22 }}>
                  {formatCurrency(b.total_revenue, "INR")}
                </span>
              </div>
            </section>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <form
            className="modal-card stack"
            onSubmit={(e) => {
              e.preventDefault();
              saveMutation.mutate();
            }}
          >
            <div className="between">
              <h3 className="serif">{editing ? "Edit brand" : "Add brand"}</h3>
              <button type="button" className="ghost" style={{ minHeight: 34 }} onClick={() => setModalOpen(false)}>
                <X size={15} />
              </button>
            </div>

            <div className="grid-2">
              <div className="field">
                <label htmlFor="br-name">Brand name</label>
                <input id="br-name" className="bento-input" value={name} onChange={(e) => setName(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="br-cat">Category</label>
                <input id="br-cat" className="bento-input" value={category} onChange={(e) => setCategory(e.target.value)} />
              </div>
            </div>

            <div className="grid-2">
              <div className="field">
                <label htmlFor="br-cname">Contact name</label>
                <input id="br-cname" className="bento-input" value={contactName} onChange={(e) => setContactName(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="br-cemail">Contact email</label>
                <input id="br-cemail" type="email" className="bento-input" value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} />
              </div>
            </div>

            <div className="grid-2">
              <div className="field">
                <label htmlFor="br-ag">Agency name</label>
                <input id="br-ag" className="bento-input" value={agencyName} onChange={(e) => setAgencyName(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="br-agnum">Agency phone</label>
                <input id="br-agnum" className="bento-input" value={agencyNumber} onChange={(e) => setAgencyNumber(e.target.value)} />
              </div>
            </div>

            {saveMutation.isError && (
              <ErrorState
                message={saveMutation.error instanceof Error ? saveMutation.error.message : "Could not save brand"}
              />
            )}

            <div className="between">
              <button type="button" className="btn" onClick={() => setModalOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn a" disabled={saveMutation.isPending}>
                {saveMutation.isPending ? "Saving..." : editing ? "Save changes" : "Create brand"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
