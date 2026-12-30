
import { useEffect, useMemo, useState } from 'react'
import api from '../services/api'
import './Users.css'

function Users() {
  const [users, setUsers] = useState([])
  const [roles, setRoles] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')

  const [modal, setModal] = useState('')
  const [selectedUser, setSelectedUser] = useState(null)
  const [saving, setSaving] = useState(false)

  const emptyForm = {
    full_name: '',
    email: '',
    phone_number: '',
    role_id: '',
    password: '',
  }

  const [form, setForm] = useState(emptyForm)
  const [pin, setPin] = useState('')

  const fetchRecords = () => Promise.all([
    api.get('/api/users'),
    api.get('/api/users/roles'),
  ]).then(([usersResponse, rolesResponse]) => {
    setUsers(usersResponse.data)
    setRoles(rolesResponse.data)
  }).catch(err => {
    setError(err.response?.data?.detail || 'Could not load users.')
  }).finally(() => setLoading(false))

  const loadData = () => {
    setLoading(true)
    setError('')
    return fetchRecords()
  }

  useEffect(() => {
    fetchRecords()
  }, [])

  const stats = useMemo(() => ({
    total: users.length,
    active: users.filter(user => user.is_active).length,
    inactive: users.filter(user => !user.is_active).length,
  }), [users])

  const filteredUsers = users.filter(user => {
    const matchesSearch =
      user.full_name.toLowerCase().includes(search.toLowerCase()) ||
      user.email.toLowerCase().includes(search.toLowerCase())

    const matchesRole =
      roleFilter === 'all' ||
      String(user.role_id) === roleFilter

    const matchesStatus =
      statusFilter === 'all' ||
      (statusFilter === 'active' && user.is_active) ||
      (statusFilter === 'inactive' && !user.is_active)

    return matchesSearch && matchesRole && matchesStatus
  })

  const openAddModal = () => {
    setSelectedUser(null)
    setForm(emptyForm)
    setError('')
    setMessage('')
    setModal('add')
  }

  const openEditModal = user => {
    setSelectedUser(user)
    setForm({
      full_name: user.full_name,
      email: user.email,
      phone_number: user.phone_number || '',
      role_id: String(user.role_id),
      password: '',
    })
    setError('')
    setMessage('')
    setModal('edit')
  }

  const openPinModal = user => {
    setSelectedUser(user)
    setPin('')
    setError('')
    setMessage('')
    setModal('pin')
  }

  const closeModal = () => {
    if (saving) return
    setModal('')
    setSelectedUser(null)
    setError('')
    setMessage('')
  }

  const handleFormChange = event => {
    const { name, value } = event.target
    setForm(previous => ({ ...previous, [name]: value }))
  }

  const handleSaveUser = async event => {
    event.preventDefault()
    setSaving(true)
    setError('')
    setMessage('')

    try {
      if (modal === 'add') {
        await api.post('/api/users', {
          ...form,
          role_id: Number(form.role_id),
        })
      } else {
        const updateData = {
          full_name: form.full_name,
          email: form.email,
          phone_number: form.phone_number || null,
          role_id: Number(form.role_id),
        }

        if (form.password) {
          updateData.password = form.password
        }

        await api.patch(`/api/users/${selectedUser.id}`, updateData)
      }

      setModal('')
      setMessage(modal === 'add'
        ? 'User created successfully.'
        : 'User updated successfully.')
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not save user.')
    } finally {
      setSaving(false)
    }
  }

  const handleToggleStatus = async user => {
    const action = user.is_active ? 'deactivate' : 'activate'

    if (!window.confirm(`Are you sure you want to ${action} ${user.full_name}?`)) {
      return
    }

    try {
      setError('')
      await api.patch(`/api/users/${user.id}`, {
        is_active: !user.is_active,
      })
      setMessage(`User ${action}d successfully.`)
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || `Could not ${action} user.`)
    }
  }

  const handleSavePin = async event => {
    event.preventDefault()
    setSaving(true)
    setError('')

    try {
      await api.patch(
        `/api/users/${selectedUser.id}/supervisor-pin`,
        { supervisor_pin: pin }
      )

      setModal('')
      setMessage('Supervisor PIN updated successfully.')
      setPin('')
      await loadData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not update PIN.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="users-page">
      <div className="users-header">
        <div>
          <h1>User Management</h1>
          <p>Manage staff accounts, roles and access permissions.</p>
        </div>

        <button className="users-primary-btn" onClick={openAddModal}>
          + Add New User
        </button>
      </div>

      {error && !modal && <div className="users-alert error">{error}</div>}
      {message && <div className="users-alert success">{message}</div>}

      <div className="users-stats">
        <div className="users-stat-card">
          <span>Total Users</span>
          <strong>{stats.total}</strong>
        </div>
        <div className="users-stat-card">
          <span>Active Users</span>
          <strong>{stats.active}</strong>
        </div>
        <div className="users-stat-card">
          <span>Inactive Users</span>
          <strong>{stats.inactive}</strong>
        </div>
      </div>

      <div className="users-toolbar">
        <input
          type="text"
          placeholder="Search by name or email..."
          value={search}
          onChange={event => setSearch(event.target.value)}
        />

        <select
          value={roleFilter}
          onChange={event => setRoleFilter(event.target.value)}
        >
          <option value="all">All Roles</option>
          {roles.map(role => (
            <option key={role.id} value={String(role.id)}>
              {role.role_name}
            </option>
          ))}
        </select>

        <select
          value={statusFilter}
          onChange={event => setStatusFilter(event.target.value)}
        >
          <option value="all">All Statuses</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
        </select>
      </div>

      <div className="users-table-card">
        <div className="users-table-heading">
          <h2>Staff Accounts</h2>
          <span>{filteredUsers.length} users found</span>
        </div>

        {loading ? (
          <div className="users-empty">Loading users...</div>
        ) : filteredUsers.length === 0 ? (
          <div className="users-empty">No users found.</div>
        ) : (
          <div className="users-table-scroll">
            <table className="users-table">
              <thead>
                <tr>
                  <th>Staff Member</th>
                  <th>Role</th>
                  <th>Phone</th>
                  <th>Status</th>
                  <th>Date Created</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {filteredUsers.map(user => (
                  <tr key={user.id}>
                    <td>
                      <div className="users-person">
                        <strong>{user.full_name}</strong>
                        <span>{user.email}</span>
                      </div>
                    </td>
                    <td>
                      <span className="users-role">
                        {user.role_name}
                      </span>
                    </td>
                    <td>{user.phone_number || '—'}</td>
                    <td>
                      <span className={`users-status ${user.is_active ? 'active' : 'inactive'}`}>
                        {user.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td>
                      {user.created_at
                        ? new Date(user.created_at).toLocaleDateString()
                        : '—'}
                    </td>
                    <td>
                      <div className="users-actions">
                        <button onClick={() => openEditModal(user)}>
                          Edit
                        </button>
                        <button onClick={() => openPinModal(user)}>
                          PIN
                        </button>
                        <button
                          className={user.is_active ? 'deactivate' : 'activate'}
                          onClick={() => handleToggleStatus(user)}
                        >
                          {user.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {modal === 'add' || modal === 'edit' ? (
        <div className="users-modal-overlay">
          <div className="users-modal">
            <div className="users-modal-header">
              <div>
                <h2>{modal === 'add' ? 'Add New User' : 'Edit User'}</h2>
                <p>Enter the staff account information below.</p>
              </div>
              <button onClick={closeModal} disabled={saving}>×</button>
            </div>

            {error && <div className="users-alert error">{error}</div>}

            <form onSubmit={handleSaveUser}>
              <label>Full Name</label>
              <input
                name="full_name"
                value={form.full_name}
                onChange={handleFormChange}
                required
                maxLength={120}
              />

              <label>Email Address</label>
              <input
                type="email"
                name="email"
                value={form.email}
                onChange={handleFormChange}
                required
              />

              <label>Phone Number</label>
              <input
                name="phone_number"
                value={form.phone_number}
                onChange={handleFormChange}
              />

              <label>Role</label>
              <select
                name="role_id"
                value={form.role_id}
                onChange={handleFormChange}
                required
              >
                <option value="">Select a role</option>
                {roles.map(role => (
                  <option key={role.id} value={String(role.id)}>
                    {role.role_name}
                  </option>
                ))}
              </select>

              <label>
                {modal === 'add' ? 'Password' : 'New Password (optional)'}
              </label>
              <input
                type="password"
                name="password"
                value={form.password}
                onChange={handleFormChange}
                minLength={8}
                required={modal === 'add'}
                placeholder={modal === 'edit' ? 'Leave blank to keep current password' : 'At least 8 characters'}
              />

              <div className="users-modal-actions">
                <button type="button" onClick={closeModal} disabled={saving}>
                  Cancel
                </button>
                <button type="submit" disabled={saving}>
                  {saving ? 'Saving...' : modal === 'add' ? 'Create User' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      ) : null}

      {modal === 'pin' && (
        <div className="users-modal-overlay">
          <div className="users-modal">
            <div className="users-modal-header">
              <div>
                <h2>Update Supervisor PIN</h2>
                <p>Set a new approval PIN for {selectedUser?.full_name}.</p>
              </div>
              <button onClick={closeModal} disabled={saving}>×</button>
            </div>

            {error && <div className="users-alert error">{error}</div>}

            <form onSubmit={handleSavePin}>
              <label>New Supervisor PIN</label>
              <input
                type="password"
                value={pin}
                onChange={event => setPin(event.target.value)}
                minLength={4}
                maxLength={64}
                required
                placeholder="Enter new PIN"
              />

              <div className="users-modal-actions">
                <button type="button" onClick={closeModal} disabled={saving}>
                  Cancel
                </button>
                <button type="submit" disabled={saving}>
                  {saving ? 'Updating...' : 'Update PIN'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export default Users
