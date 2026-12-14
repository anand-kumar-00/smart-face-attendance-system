import { useEffect, useState } from 'react'

import PageHeader from '../components/layout/PageHeader'
import attendanceApi from '../services/attendanceService'
import useToast from '../hooks/useToast'

const EMPTY_LOCATION = {
  name: '', building: '', room_number: '', latitude: '', longitude: '',
  radius_meters: 50, max_accuracy_meters: 35, active: true,
}

export default function AdminLocations() {
  const toast = useToast()
  const [locations, setLocations] = useState([])
  const [classes, setClasses] = useState([])
  const [form, setForm] = useState(EMPTY_LOCATION)
  const [editingId, setEditingId] = useState(null)
  const [audit, setAudit] = useState(null)
  const [loading, setLoading] = useState(true)

  const refresh = async () => {
    setLoading(true)
    try {
      const [nextLocations, nextClasses] = await Promise.all([
        attendanceApi.listLocations(), attendanceApi.listAssignableClasses(),
      ])
      setLocations(nextLocations)
      setClasses(nextClasses)
    } catch (error) {
      toast.error(error.response?.status === 403 ? 'Administrator access required.' : 'Could not load classroom locations.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { refresh() }, [])

  const save = async (event) => {
    event.preventDefault()
    const values = {
      ...form,
      latitude: Number(form.latitude),
      longitude: Number(form.longitude),
      radius_meters: Number(form.radius_meters),
      max_accuracy_meters: Number(form.max_accuracy_meters),
    }
    try {
      if (editingId) await attendanceApi.updateLocation(editingId, values)
      else await attendanceApi.createLocation(values)
      toast.success(editingId ? 'Classroom location updated.' : 'Classroom location created.')
      setForm(EMPTY_LOCATION)
      setEditingId(null)
      await refresh()
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Could not save classroom location.')
    }
  }

  const edit = (location) => {
    setEditingId(location.id)
    setForm({
      name: location.name, building: location.building, room_number: location.room_number,
      latitude: location.latitude, longitude: location.longitude,
      radius_meters: location.radius_meters, max_accuracy_meters: location.max_accuracy_meters,
      active: location.active,
    })
  }

  const assign = async (classItem, locationId) => {
    if (!locationId) return
    try {
      await attendanceApi.assignClassLocation(classItem.id, classItem.owner_id, locationId)
      toast.success(`Classroom assigned to ${classItem.name}.`)
      await refresh()
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Could not assign classroom.')
    }
  }

  const showAudit = async (location) => {
    try { setAudit({ location, entries: await attendanceApi.listLocationAudit(location.id) }) }
    catch { toast.error('Could not load the location audit history.') }
  }

  const useCurrentLocation = () => {
    if (!navigator.geolocation) {
      toast.error('Location is unavailable in this browser.')
      return
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => setForm((current) => ({
        ...current,
        latitude: coords.latitude,
        longitude: coords.longitude,
      })),
      () => toast.error('Could not read this device location. Enter coordinates manually.'),
      { enableHighAccuracy: true, maximumAge: 0, timeout: 15000 },
    )
  }

  return (
    <>
      <PageHeader title="Classroom locations" description="Manage approved classrooms and assign them to staff classes. Coordinates and geofence settings are visible to administrators only." />
      <section className="card">
        <div className="card__header"><h2>{editingId ? 'Edit location' : 'Add classroom location'}</h2></div>
        <form className="setup-grid" onSubmit={save}>
          {[
            ['name', 'Display name', 'text'], ['building', 'Building', 'text'], ['room_number', 'Room', 'text'],
            ['latitude', 'Latitude', 'number'], ['longitude', 'Longitude', 'number'],
            ['radius_meters', 'Radius (meters)', 'number'], ['max_accuracy_meters', 'Maximum GPS accuracy (meters)', 'number'],
          ].map(([key, label, type]) => (
            <label className="form-field" key={key}>
              <span className="form-field__label">{label}</span>
              <input className="input" required type={type} step={type === 'number' ? 'any' : undefined}
                min={key === 'latitude' ? -90 : key === 'longitude' ? -180 : key.includes('meters') ? 5 : undefined}
                max={key === 'latitude' ? 90 : key === 'longitude' ? 180 : key === 'radius_meters' ? 500 : key === 'max_accuracy_meters' ? 100 : undefined}
                value={form[key]} onChange={(event) => setForm((current) => ({ ...current, [key]: event.target.value }))} />
            </label>
          ))}
          <div className="form-field"><span className="form-field__label">Coordinates</span><button type="button" className="button button--secondary" onClick={useCurrentLocation}>Use current GPS location</button></div>
          <div className="form-field"><span className="form-field__label">&nbsp;</span><button className="button button--primary" type="submit">{editingId ? 'Save changes' : 'Create location'}</button></div>
        </form>
        {editingId && <button type="button" className="button button--secondary" onClick={() => { setForm(EMPTY_LOCATION); setEditingId(null) }}>Cancel edit</button>}
      </section>

      <section className="card">
        <div className="card__header"><h2>Locations</h2></div>
        {loading ? <p role="status">Loading locations…</p> : locations.length === 0 ? <p>No classroom locations yet.</p> : (
          <div className="data-table__scroll"><table className="data-table"><thead><tr><th>Name</th><th>Coordinates</th><th>Radius</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>{locations.map((location) => <tr key={location.id}>
              <td>{location.name}<br /><small>{location.building} · {location.room_number}</small></td>
              <td>{location.latitude}, {location.longitude}</td><td>{location.radius_meters} m</td><td>{location.active ? 'Active' : 'Inactive'}</td>
              <td className="table-actions"><button className="button button--secondary" onClick={() => edit(location)}>Edit</button>
                <button className="button button--secondary" onClick={async () => { await attendanceApi.setLocationActive(location.id, !location.active); await refresh() }}>{location.active ? 'Deactivate' : 'Reactivate'}</button>
                <button className="button button--secondary" onClick={async () => { if (!window.confirm(`Delete ${location.name}? Referenced locations cannot be deleted.`)) return; try { await attendanceApi.deleteLocation(location.id); await refresh() } catch (error) { toast.error(error.response?.data?.detail || 'Could not delete location.') } }}>Delete</button>
                <button className="button button--secondary" onClick={() => showAudit(location)}>Audit</button></td>
            </tr>)}</tbody></table></div>
        )}
      </section>

      <section className="card">
        <div className="card__header"><h2>Class assignments</h2></div>
        {classes.length === 0 ? <p>No classes are available for assignment.</p> : <div className="data-table__scroll"><table className="data-table"><thead><tr><th>Class</th><th>Owner</th><th>Classroom</th></tr></thead><tbody>
          {classes.map((classItem) => <tr key={`${classItem.owner_id}:${classItem.id}`}><td>{classItem.name}</td><td>{classItem.owner_id}</td><td><select className="input" aria-label={`Classroom for ${classItem.name}`} value={classItem.location_id || ''} onChange={(event) => assign(classItem, event.target.value)}><option value="">Unassigned</option>{locations.filter((location) => location.active).map((location) => <option key={location.id} value={location.id}>{location.building} · {location.room_number}</option>)}</select></td></tr>)}
        </tbody></table></div>}
      </section>

      {audit && <section className="card" aria-live="polite"><div className="card__header"><h2>Audit history: {audit.location.name}</h2><button className="button button--secondary" onClick={() => setAudit(null)}>Close</button></div><ul>{audit.entries.map((entry) => <li key={entry.id}>{new Date(entry.timestamp).toLocaleString()} · {entry.action} · {entry.actor_id} · {entry.changed_fields.join(', ') || 'record'}</li>)}</ul></section>}
    </>
  )
}
