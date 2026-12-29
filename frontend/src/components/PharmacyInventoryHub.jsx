import React, { useEffect, useState } from 'react';
import { AlertOctagon, Package, Pill, PlusCircle } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function PharmacyInventoryHub() {
  const { sessionEpoch } = useAuth();
  const [phmAlerts, setPhmAlerts] = useState([]);
  const [invAlerts, setInvAlerts] = useState([]);
  const [rxQueue, setRxQueue] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [toast, setToast] = useState(null);
  const [poForm, setPoForm] = useState({
    supplier_id: '',
    order_category: 'CONSUMABLES',
    item_summary: 'N95 Respirator Masks & IV Cannulas Bulk Restock',
    total_amount_inr: '75000',
    rationale: 'Emergency restock for high-occupancy ICU wards'
  });

  async function loadAll() {
    setPhmAlerts([]);
    setRxQueue([]);
    setInvAlerts([]);
    setSuppliers([]);
    try {
      const [pa, rx] = await Promise.all([
        apiRequest('/api/v1/pharmacy/alerts?limit=10'),
        apiRequest('/api/v1/pharmacy/prescriptions?dispense_status=PENDING&limit=10')
      ]);
      setPhmAlerts(pa);
      setRxQueue(rx);
    } catch {
      setPhmAlerts([]);
      setRxQueue([]);
    }
    try {
      const [ia, sup] = await Promise.all([
        apiRequest('/api/v1/inventory/alerts?limit=10'),
        apiRequest('/api/v1/inventory/suppliers')
      ]);
      setInvAlerts(ia);
      setSuppliers(sup);
      if (sup[0] && !poForm.supplier_id) {
        setPoForm((prev) => ({ ...prev, supplier_id: sup[0].supplier_id }));
      }
    } catch {
      setInvAlerts([]);
    }
  }

  useEffect(() => {
    loadAll();
  }, [sessionEpoch]);

  async function handleDispense(rxId) {
    try {
      const res = await apiRequest(`/api/v1/pharmacy/prescriptions/${rxId}/dispense`, { method: 'POST' });
      setToast({ type: 'success', title: 'Dispensed Safely', message: `${res.medication} dispensed (Allergy Check: PASSED).` });
      loadAll();
    } catch (err) {
      if (err.status === 409) {
        setToast({
          type: 'danger',
          title: '409 ALLERGY CONFLICT BLOCKED',
          message: err.message
        });
      } else {
        setToast({ type: 'danger', title: `Error (${err.status})`, message: err.message });
      }
    }
  }

  async function handleCreatePo(e) {
    e.preventDefault();
    try {
      const res = await apiRequest('/api/v1/inventory/purchase-orders', {
        method: 'POST',
        body: {
          ...poForm,
          total_amount_inr: Number(poForm.total_amount_inr)
        }
      });
      setToast({
        type: res.requires_human_approval ? 'warning' : 'success',
        title: res.requires_human_approval ? 'HITL Approval Required (> ₹50,000)' : 'Purchase Order Approved',
        message: `${res.po_number} created with status ${res.status}${res.approval_id ? ` (Approval ${res.approval_id})` : ''}.`
      });
    } catch (err) {
      setToast({ type: 'danger', title: 'PO Failed', message: err.message });
    }
  }

  const amountNum = Number(poForm.total_amount_inr || 0);

  return (
    <div className="space-y-5">
      {toast && (
        <div
          className={`rounded-xl p-4 border flex items-start justify-between gap-3 ${
            toast.type === 'danger'
              ? 'bg-rose-50 border-rose-300 text-rose-900'
              : toast.type === 'warning'
              ? 'bg-amber-50 border-amber-300 text-amber-900'
              : 'bg-emerald-50 border-emerald-300 text-emerald-900'
          }`}
        >
          <div className="flex items-start gap-2.5">
            <AlertOctagon className="w-5 h-5 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold text-sm">{toast.title}</p>
              <p className="text-xs mt-0.5">{toast.message}</p>
            </div>
          </div>
          <button onClick={() => setToast(null)} className="text-xs font-semibold underline">
            Dismiss
          </button>
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <Pill className="w-4 h-4 text-tealmed-600" />
            <h3 className="font-semibold text-sm text-navy-900">Pharmacy Alerts ({phmAlerts.length})</h3>
          </div>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {phmAlerts.map((a) => (
              <div key={a.batch_id} className="flex items-center justify-between text-xs bg-slate-50 border border-slate-100 rounded-lg p-2.5">
                <div>
                  <p className="font-semibold text-slate-800">{a.brand_name} ({a.generic_name})</p>
                  <p className="text-slate-500">Qty: {a.quantity_on_hand} / Reorder {a.reorder_level} · Exp {a.expiry_date}</p>
                </div>
                <span className="px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 font-semibold">{a.stock_status}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <Package className="w-4 h-4 text-amber-600" />
            <h3 className="font-semibold text-sm text-navy-900">Hospital Inventory Alerts ({invAlerts.length})</h3>
          </div>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {invAlerts.map((a) => (
              <div key={a.item_id} className="flex items-center justify-between text-xs bg-slate-50 border border-slate-100 rounded-lg p-2.5">
                <div>
                  <p className="font-semibold text-slate-800">{a.item_name}</p>
                  <p className="text-slate-500">{a.supplier_name} · Qty {a.quantity_on_hand} {a.unit_of_measure}</p>
                </div>
                <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">{a.stock_status}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm overflow-x-auto">
          <h3 className="font-semibold text-sm text-navy-900 mb-3">Prescription Dispensing Queue (Allergy Guard)</h3>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-2">Patient</th>
                <th className="py-2 pr-2">Medication</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rxQueue.map((rx) => (
                <tr key={rx.prescription_id}>
                  <td className="py-2 pr-2 font-medium text-slate-800">{rx.patient_name}</td>
                  <td className="py-2 pr-2 text-slate-600">{rx.brand_name} ({rx.generic_name})</td>
                  <td className="py-2">
                    <button
                      onClick={() => handleDispense(rx.prescription_id)}
                      className="px-2.5 py-1 rounded-md bg-tealmed-600 text-white hover:bg-tealmed-700 font-medium"
                    >
                      Dispense
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <form onSubmit={handleCreatePo} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
          <div className="flex items-center gap-2">
            <PlusCircle className="w-4 h-4 text-tealmed-600" />
            <h3 className="font-semibold text-sm text-navy-900">Create Purchase Order (HITL Gate &gt; ₹50,000)</h3>
          </div>
          <div className="grid sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block text-slate-600 mb-1">Supplier</label>
              <select
                value={poForm.supplier_id}
                onChange={(e) => setPoForm({ ...poForm, supplier_id: e.target.value })}
                className="w-full px-2.5 py-2 rounded-lg border border-slate-300"
              >
                {suppliers.map((s) => (
                  <option key={s.supplier_id} value={s.supplier_id}>{s.supplier_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-slate-600 mb-1">Total Amount (INR)</label>
              <input
                type="number"
                value={poForm.total_amount_inr}
                onChange={(e) => setPoForm({ ...poForm, total_amount_inr: e.target.value })}
                className="w-full px-2.5 py-2 rounded-lg border border-slate-300 font-mono"
              />
            </div>
          </div>
          <div className="text-xs">
            <label className="block text-slate-600 mb-1">Item Summary</label>
            <input
              value={poForm.item_summary}
              onChange={(e) => setPoForm({ ...poForm, item_summary: e.target.value })}
              className="w-full px-2.5 py-2 rounded-lg border border-slate-300"
            />
          </div>
          {amountNum > 50000 && (
            <p className="text-xs bg-amber-50 text-amber-800 border border-amber-200 rounded-lg px-3 py-2">
              Exceeds ₹50,000 SOP-INV-007 threshold — will automatically queue in Human-in-the-Loop Approval Inbox.
            </p>
          )}
          <button type="submit" className="w-full py-2 rounded-lg bg-navy-900 text-white text-xs font-semibold hover:bg-navy-800">
            Submit Purchase Order
          </button>
        </form>
      </div>
    </div>
  );
}
