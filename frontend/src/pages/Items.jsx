import { useNavigate } from 'react-router-dom'
import ExpiryPhoto from '../components/ExpiryPhoto'
import BarcodeScanner from '../components/BarcodeScanner'

import { useEffect, useMemo, useState } from 'react'
import {
  Search,
  Plus,
  Package,
  Layers,
  CheckCircle2,
  AlertTriangle,
  Pencil,
  Trash2,
  X,
  Save,
  RefreshCw,
  Filter,
  Barcode,
} from 'lucide-react'
import api from '../services/api'
import './Items.css'

const emptyForm = {
  name: '',
  sku: '',
  category_id: '',
  base_uom: 'pcs',
  barcode: '',
  outer_pack_barcode: '',
  pack_uom: '',
  abc_class: '',
  pack_conversion_factor: 1,
  reorder_point: 0,
  lead_time_days: 1,
  safety_stock: 0,
  unit_cost: 0,
  selling_price: 0,
  first_expiry_alert_days: 30,
  second_expiry_alert_days: 14,
  is_active: true,
}

function Items({ setReceiptDraft }) {
  const navigate = useNavigate()
  const [label, setLabel] = useState({})
  const [items, setItems] = useState([])
  const [categories, setCategories] = useState([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [search, setSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [showModal, setShowModal] = useState(false)
  const [editingItem, setEditingItem] = useState(null)
  const [form, setForm] = useState(emptyForm)

  const fetchRecords = () => Promise.all([
    api.get('/api/items'),
    api.get('/api/categories'),
  ]).then(([itemsResponse, categoriesResponse]) => {
    setItems(itemsResponse.data)
    setCategories(categoriesResponse.data)
  }).catch(err => {
    setError(
      err.response?.data?.detail ||
      'Could not load items. Please check that the backend is running.'
    )
  }).finally(() => setLoading(false))

  const loadData = () => {
    setLoading(true)
    setError('')
    return fetchRecords()
  }

  useEffect(() => {
    fetchRecords()
  }, [])

  const categoryName = (categoryId) => {
    const category = categories.find(
      (item) => item.id === Number(categoryId)
    )
    return category?.name || 'Unassigned'
  }

  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      const searchValue = search.toLowerCase()

      const matchesSearch =
        item.name.toLowerCase().includes(searchValue) ||
        item.sku.toLowerCase().includes(searchValue) ||
        (item.barcode || '').toLowerCase().includes(searchValue)

      const matchesCategory =
        categoryFilter === 'all' ||
        String(item.category_id) === categoryFilter

      const matchesStatus =
        statusFilter === 'all' ||
        (statusFilter === 'active' && item.is_active) ||
        (statusFilter === 'inactive' && !item.is_active)

      return matchesSearch && matchesCategory && matchesStatus
    })
  }, [items, search, categoryFilter, statusFilter])

  const activeCount = items.filter((item) => item.is_active).length
  const inactiveCount = items.length - activeCount

  const openAddModal = () => {
    setEditingItem(null)
    setForm(emptyForm)
    setError('')
    setLabel({number:'', manufactured:'', expiry:'', detected:{}})
    setShowModal(true)
  }

  const openEditModal = (item) => {
    setEditingItem(item)
    setForm({
      ...emptyForm,
      ...item,
      category_id: String(item.category_id),
      abc_class: item.abc_class || '',
    })
    setError('')
    setLabel({number:'', manufactured:'', expiry:'', detected:{}})
    setShowModal(true)
  }

  const closeModal = () => {
    if (saving) return
    setShowModal(false)
    setEditingItem(null)
    setForm(emptyForm)
  }

  const handleChange = (event) => {
    const { name, value, type, checked } = event.target
    setForm((current) => ({
      ...current,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setSuccess('')

    if (label.uploading || saving) return
    if (label.file && (!form.is_active || !label.photo)) {
      setError('A photographed batch needs an active item and a successful upload. Retry or remove the photo.')
      return
    }
    if (!form.category_id) {
      setError('Please select a category.')
      return
    }

    if (
      Number(form.first_expiry_alert_days) <=
      Number(form.second_expiry_alert_days)
    ) {
      setError('The first expiry alert must be greater than the second alert.')
      return
    }

    const payload = {
      name: form.name.trim(),
      sku: form.sku?.trim() || null,
      category_id: Number(form.category_id),
      base_uom: form.base_uom.trim(),
      barcode: form.barcode?.trim() || null,
      outer_pack_barcode: form.outer_pack_barcode?.trim() || null,
      pack_uom: form.pack_uom?.trim() || null,
      abc_class: form.abc_class || null,
      pack_conversion_factor: Number(form.pack_conversion_factor),
      reorder_point: Number(form.reorder_point),
      lead_time_days: Number(form.lead_time_days),
      safety_stock: Number(form.safety_stock),
      unit_cost: Number(form.unit_cost),
      selling_price: Number(form.selling_price),
      first_expiry_alert_days: Number(form.first_expiry_alert_days),
      second_expiry_alert_days: Number(form.second_expiry_alert_days),
      is_active: form.is_active,
    }

    setSaving(true)
    let itemId = editingItem?.id

    try {
      if (editingItem) {
        const response = await api.patch(
          `/api/items/${editingItem.id}`,
          payload
        )

        setItems((current) =>
          current.map((item) =>
            item.id === editingItem.id ? response.data : item
          )
        )
        setSuccess('Item updated successfully.')
      } else {
        const response = await api.post('/api/items', payload)
        itemId = response.data.id
        setItems((current) => [...current, response.data])
        setSuccess('Item added successfully.')
      }

      if (label.file) {
        setReceiptDraft({...label, item:itemId, unit:payload.base_uom, confirmed:false})
        navigate('/movements')
      }
      setShowModal(false)
      setEditingItem(null)
      setForm(emptyForm)
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'Unable to save this item. Please check your details and try again.'
      )
    } finally {
      setSaving(false)
    }
  }

  const toggleStatus = async (item) => {
    setError('')
    setSuccess('')

    try {
      const response = await api.patch(`/api/items/${item.id}`, {
        is_active: !item.is_active,
      })

      setItems((current) =>
        current.map((record) =>
          record.id === item.id ? response.data : record
        )
      )

      setSuccess(
        response.data.is_active
          ? 'Item activated successfully.'
          : 'Item deactivated successfully.'
      )
    } catch (err) {
      setError(
        err.response?.data?.detail || 'Could not update item status.'
      )
    }
  }

  const deleteItem = async (item) => {
    const confirmed = window.confirm(
      `Are you sure you want to delete "${item.name}"?`
    )

    if (!confirmed) return

    setError('')
    setSuccess('')

    try {
      await api.delete(`/api/items/${item.id}`)
      setItems((current) =>
        current.filter((record) => record.id !== item.id)
      )
      setSuccess('Item deleted successfully.')
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        'This item could not be deleted. It may already be linked to stock records.'
      )
    }
  }

  return (
    <div className="items-page">
      <div className="items-page-header">
        <div>
          <span className="items-eyebrow">INVENTORY MANAGEMENT</span>
          <h1>Items Catalog</h1>
          <p>Manage your products, item details and stock control settings.</p>
        </div>

        <button className="items-primary-btn" onClick={openAddModal}>
          <Plus size={18} />
          Add New Item
        </button>
      </div>

      {error && !showModal && (
        <div className="items-alert items-alert-error">
          <AlertTriangle size={18} />
          <span>{error}</span>
          <button onClick={() => setError('')} aria-label="Dismiss error">
            <X size={17} />
          </button>
        </div>
      )}

      {success && (
        <div className="items-alert items-alert-success">
          <CheckCircle2 size={18} />
          <span>{success}</span>
          <button onClick={() => setSuccess('')} aria-label="Dismiss message">
            <X size={17} />
          </button>
        </div>
      )}

      <div className="items-stats-grid">
        <div className="items-stat-card">
          <div className="items-stat-icon blue">
            <Package size={21} />
          </div>
          <div>
            <span>Total Items</span>
            <strong>{items.length}</strong>
            <small>Products in catalog</small>
          </div>
        </div>

        <div className="items-stat-card">
          <div className="items-stat-icon purple">
            <Layers size={21} />
          </div>
          <div>
            <span>Categories</span>
            <strong>{categories.length}</strong>
            <small>Product groups</small>
          </div>
        </div>

        <div className="items-stat-card">
          <div className="items-stat-icon green">
            <CheckCircle2 size={21} />
          </div>
          <div>
            <span>Active Items</span>
            <strong>{activeCount}</strong>
            <small>Available in catalog</small>
          </div>
        </div>

        <div className="items-stat-card">
          <div className="items-stat-icon orange">
            <AlertTriangle size={21} />
          </div>
          <div>
            <span>Inactive Items</span>
            <strong>{inactiveCount}</strong>
            <small>Not currently active</small>
          </div>
        </div>
      </div>

      <section className="items-content-card">
        <div className="items-content-heading">
          <div>
            <h2>Product List</h2>
            <p>View and manage all registered items.</p>
          </div>

          <button
            className="items-refresh-btn"
            onClick={() => { setLoading(true); setError(''); loadData() }}
            disabled={loading}
            title="Refresh items"
          >
            <RefreshCw size={16} />
            Refresh
          </button>
        </div>

        <div className="items-toolbar">
          <div className="items-search">
            <Search size={18} />
            <input
              type="text"
              placeholder="Search by item name, SKU or barcode..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <div className="items-filter">
            <Filter size={16} />
            <select
              value={categoryFilter}
              onChange={(event) => setCategoryFilter(event.target.value)}
            >
              <option value="all">All Categories</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
          </div>

          <div className="items-filter">
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="all">All Status</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
        </div>

        <div className="items-table-wrap">
          <table className="items-table">
            <thead>
              <tr>
                <th>ITEM DETAILS</th>
                <th>SKU</th>
                <th>CATEGORY</th>
                <th>ABC</th>
                <th>BASE / PACK</th>
                <th>REORDER POINT</th>
                <th>EXPIRY ALERTS (DAYS)</th>
                <th>UNIT COST</th>
                <th>SELLING PRICE</th>
                <th>STATUS</th>
                <th>ACTIONS</th>
              </tr>
            </thead>

            <tbody>
              {loading ? (
                <tr>
                  <td colSpan="11" className="items-table-message">
                    <RefreshCw className="items-spin" size={20} />
                    Loading items...
                  </td>
                </tr>
              ) : filteredItems.length === 0 ? (
                <tr>
                  <td colSpan="11" className="items-table-message">
                    <Package size={25} />
                    <strong>No items found</strong>
                    <span>
                      {items.length === 0
                        ? 'Add your first product to get started.'
                        : 'Try changing your search or filters.'}
                    </span>
                  </td>
                </tr>
              ) : (
                filteredItems.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <div className="items-name-cell">
                        <div className="items-product-icon">
                          <Package size={18} />
                        </div>
                        <div>
                          <strong>{item.name}</strong>
                          <span>Item #{item.id}</span>
                        </div>
                      </div>
                    </td>
                    <td>
                      <span className="items-sku">{item.sku}</span>
                    </td>
                    <td>{categoryName(item.category_id)}</td>
                    <td>{item.abc_class || "—"}</td>
                    <td>{item.base_uom}{item.pack_uom && <> / {item.pack_uom} (×{item.pack_conversion_factor})</>}</td>
                    <td>{item.reorder_point}</td>
                    <td>{item.first_expiry_alert_days} / {item.second_expiry_alert_days}</td>
                    <td>{item.unit_cost}</td>
                    <td>{item.selling_price}</td>
                    <td>
                      <span
                        className={`items-status ${
                          item.is_active ? 'active' : 'inactive'
                        }`}
                      >
                        {item.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td>
                      <div className="items-actions">
                        <button
                          className="items-action-btn edit"
                          onClick={() => openEditModal(item)}
                          title="Edit item"
                        >
                          <Pencil size={16} />
                        </button>
                        <button
                          className="items-action-btn status"
                          onClick={() => toggleStatus(item)}
                          title={item.is_active ? 'Deactivate item' : 'Activate item'}
                        >
                          {item.is_active ? (
                            <X size={16} />
                          ) : (
                            <CheckCircle2 size={16} />
                          )}
                        </button>
                        <button
                          className="items-action-btn delete"
                          onClick={() => deleteItem(item)}
                          title="Delete item"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="items-table-footer">
          <span>
            Showing <strong>{filteredItems.length}</strong> of{' '}
            <strong>{items.length}</strong> items
          </span>
        </div>
      </section>

      {showModal && (
        <div className="items-modal-overlay" onMouseDown={closeModal}>
          <div
            className="items-modal"
            onMouseDown={(event) => event.stopPropagation()}
          >
            <div className="items-modal-header">
              <div>
                <span className="items-eyebrow">
                  {editingItem ? 'UPDATE PRODUCT' : 'NEW PRODUCT'}
                </span>
                <h2>{editingItem ? 'Edit Item' : 'Add New Item'}</h2>
                <p>
                  {editingItem
                    ? 'Update the product information below.'
                    : 'Enter the details to register a new product.'}
                </p>
              </div>
              <button
                className="items-modal-close"
                onClick={closeModal}
                aria-label="Close form"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleSubmit}>
              <div className="items-form-body">
                {error && (
                  <div className="items-alert items-alert-error">
                    <AlertTriangle size={17} />
                    <span>{error}</span>
                  </div>
                )}

                <div className="items-form-section">
                  <h3><Package size={17} /> Basic Information</h3>

                  <div className="items-form-grid">
                    <label className="items-field full">
                      Item Name *
                      <input
                        name="name"
                        value={form.name}
                        onChange={handleChange}
                        placeholder="e.g. Bottled Water"
                        maxLength="150"
                        required
                      />
                    </label>

                    <label className="items-field">
                      SKU
                      <input
                        name="sku"
                        value={form.sku || ''}
                        onChange={handleChange}
                        placeholder="Leave blank for automatic SKU"
                        maxLength="80"
                      />
                      <small>Leave blank to generate automatically.</small>
                    </label>

                    <label className="items-field">
                      Category *
                      <select
                        name="category_id"
                        value={form.category_id}
                        onChange={handleChange}
                        required
                      >
                        <option value="">Select category</option>
                        {categories.map((category) => (
                          <option key={category.id} value={category.id}>
                            {category.name}
                          </option>
                        ))}
                      </select>
                    </label>

                    <label className="items-field">
                      Base Unit *
                      <input
                        name="base_uom"
                        value={form.base_uom}
                        onChange={handleChange}
                        placeholder="e.g. pcs, carton, kg"
                        maxLength="30"
                        required
                      />
                    </label>

                    <label className="items-field">
                      ABC Classification
                      <select
                        name="abc_class"
                        value={form.abc_class}
                        onChange={handleChange}
                      >
                        <option value="">Not classified</option>
                        <option value="A">Class A</option>
                        <option value="B">Class B</option>
                        <option value="C">Class C</option>
                      </select>
                    </label>
                  </div>
                </div>

                <div className="items-form-section">
                  <h3><Barcode size={17} /> Barcode & Packaging</h3>

                  <div className="items-form-grid">
                    {[
                      ['barcode', 'Barcode', 'Scan barcode'],
                      ['outer_pack_barcode', 'Outer Pack Barcode', 'Scan outer pack'],
                    ].map(([name, title, scanLabel]) => (
                      <div key={name} className="min-w-0 space-y-2">
                        <p className="text-sm font-medium text-slate-700">
                          {title}{name === 'outer_pack_barcode' && ' (optional)'}
                        </p>
                        <div aria-live="polite">
                          {form[name] && (
                            <div className="flex items-center justify-between gap-3">
                              <code className="break-all font-semibold text-slate-900">{form[name]}</code>
                              <button
                                type="button"
                                aria-label={`Clear ${title}`}
                                className="text-sm text-red-700 hover:underline"
                                onClick={() => setForm(current => ({ ...current, [name]: '' }))}
                              >
                                Clear
                              </button>
                            </div>
                          )}
                        </div>
                        <BarcodeScanner
                          label={form[name] ? `Rescan ${title.toLowerCase()}` : scanLabel}
                          maxLength={100}
                          onScan={value => setForm(current => ({ ...current, [name]: value }))}
                        />
                      </div>
                    ))}

                    <label className="items-field">
                      Pack Unit
                      <input
                        name="pack_uom"
                        value={form.pack_uom || ''}
                        onChange={handleChange}
                        placeholder="e.g. carton"
                        maxLength="30"
                      />
                    </label>

                    <label className="items-field">
                      Pack Conversion Factor
                      <input
                        type="number"
                        name="pack_conversion_factor"
                        min="1"
                        value={form.pack_conversion_factor}
                        onChange={handleChange}
                        required
                      />
                    </label>
                  </div>
                </div>

                <div className="items-form-section">
                  <fieldset disabled={saving}>
                    <ExpiryPhoto heading="Scan manufacturing and expiry dates" line={label}
                      update={patch => setLabel(current => ({...current,...patch}))}/>
                    <p className="mt-2 text-sm text-slate-600">
                      Dates belong to a batch. With a photo attached, saving opens Receiving for confirmation and quantity.
                    </p>
                  </fieldset>
                </div>

                <div className="items-form-section">
                  <h3><Layers size={17} /> Stock Control</h3>

                  <div className="items-form-grid">
                    <label className="items-field">
                      Reorder Point
                      <input
                        type="number"
                        name="reorder_point"
                        min="0"
                        value={form.reorder_point}
                        onChange={handleChange}
                      />
                    </label>

                    <label className="items-field">
                      Safety Stock
                      <input
                        type="number"
                        name="safety_stock"
                        min="0"
                        value={form.safety_stock}
                        onChange={handleChange}
                      />
                    </label>

                    <label className="items-field">
                      Lead Time (Days)
                      <input
                        type="number"
                        name="lead_time_days"
                        min="0"
                        value={form.lead_time_days}
                        onChange={handleChange}
                      />
                    </label>
                  </div>
                </div>

                <div className="items-form-section">
                  <h3>Pricing & Expiry Alerts</h3>

                  <div className="items-form-grid">
                    <label className="items-field">
                      Unit Cost
                      <input
                        type="number"
                        name="unit_cost"
                        min="0"
                        step="0.01"
                        value={form.unit_cost}
                        onChange={handleChange}
                      />
                    </label>

                    <label className="items-field">
                      Selling Price
                      <input
                        type="number"
                        name="selling_price"
                        min="0"
                        step="0.01"
                        value={form.selling_price}
                        onChange={handleChange}
                      />
                    </label>

                    <label className="items-field">
                      First Expiry Alert (Days)
                      <input
                        type="number"
                        name="first_expiry_alert_days"
                        min="0"
                        value={form.first_expiry_alert_days}
                        onChange={handleChange}
                      />
                    </label>

                    <label className="items-field">
                      Second Expiry Alert (Days)
                      <input
                        type="number"
                        name="second_expiry_alert_days"
                        min="0"
                        value={form.second_expiry_alert_days}
                        onChange={handleChange}
                      />
                    </label>
                  </div>
                </div>

                <label className="items-active-toggle">
                  <input
                    type="checkbox"
                    name="is_active"
                    checked={form.is_active}
                    onChange={handleChange}
                  />
                  <span>
                    <strong>Active item</strong>
                    <small>Allow this item to be used in inventory operations.</small>
                  </span>
                </label>
              </div>

              <div className="items-modal-footer">
                <button
                  type="button"
                  className="items-cancel-btn"
                  onClick={closeModal}
                  disabled={saving}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="items-primary-btn"
                  disabled={saving || label.uploading}
                >
                  <Save size={17} />
                  {saving
                    ? 'Saving...'
                    : label.file ? 'Save and receive batch' : editingItem
                      ? 'Save Changes'
                      : 'Create Item'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default Items
