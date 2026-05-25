"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuth } from "@/context/AuthContext";
import { getPatientProfile, updatePatientProfile } from "@/lib/api-client";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardFooter } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/hooks/use-toast";
import { UserCircle, Save, Loader2 } from "lucide-react";

export function PatientProfile() {
  const { user, token } = useAuth();
  const { toast } = useToast();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  
  const [profile, setProfile] = useState({
    name: "",
    phone: "",
    dateOfBirth: "",
    emergencyContact: "",
    allergies: "",
    chronicConditions: "",
    medications: "",
    priorSurgeries: "",
    medicalHistory: "",
    notes: "",
  });
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);

  const fetchProfile = useCallback(async () => {
    if (!user || !token) return;
    setLoading(true);
    try {
      const data = await getPatientProfile(token);
      setProfile({
        name: data.name || "",
        phone: data.phone || "",
        dateOfBirth: data.date_of_birth || "",
        emergencyContact: data.emergency_contact || "",
        allergies: data.allergies || "",
        chronicConditions: data.chronic_conditions || "",
        medications: data.medications || "",
        priorSurgeries: data.prior_surgeries || "",
        medicalHistory: data.history?.length ? data.history[data.history.length - 1].notes || "" : "",
        notes: data.notes || "",
      });
      setLastUpdated(data.updated_at || null);
    } catch (error: any) {
      console.error("Error fetching profile:", error);
      toast({
        variant: "destructive",
        title: "Error Loading Profile",
        description: "Could not load your profile data.",
      });
    } finally {
      setLoading(false);
    }
  }, [user, token, toast]);

  useEffect(() => {
    fetchProfile();
  }, [fetchProfile]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user || !token) return;
    setSaving(true);

    try {
      await updatePatientProfile(token, {
        name: profile.name,
        phone: profile.phone,
        dateOfBirth: profile.dateOfBirth,
        emergencyContact: profile.emergencyContact,
        allergies: profile.allergies,
        chronicConditions: profile.chronicConditions,
        medications: profile.medications,
        priorSurgeries: profile.priorSurgeries,
        medicalHistory: profile.medicalHistory,
        notes: profile.notes,
      });

      toast({
        title: "Profile Updated",
        description: "Your personal information has been saved securely.",
      });
    } catch (error: any) {
      console.error("Error saving profile:", error);
      toast({
        variant: "destructive",
        title: "Save Failed",
        description: "We encountered an issue while saving your profile.",
      });
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <Card className="border-none shadow-lg bg-card/50 backdrop-blur-sm">
        <CardContent className="flex items-center justify-center h-64">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="border-none shadow-lg bg-card/50 backdrop-blur-sm">
      <CardHeader className="pb-7">
        <CardTitle className="text-xl flex items-center gap-2 font-bold tracking-tight">
          <UserCircle className="w-5 h-5 text-primary" />
          My Profile
        </CardTitle>
        <CardDescription>
          Manage details used to prefill appointment bookings.
          {lastUpdated ? ` Last updated ${new Date(lastUpdated).toLocaleString()}.` : ""}
        </CardDescription>
      </CardHeader>
      <form onSubmit={handleSave}>
        <CardContent className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-2">
              <Label htmlFor="email">Email Address (Read-only)</Label>
              <Input id="email" type="email" value={user?.email || ""} disabled className="bg-muted" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="name">Full Name</Label>
              <Input 
                id="name" 
                placeholder="John Doe" 
                value={profile.name}
                onChange={(e) => setProfile({ ...profile, name: e.target.value })}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="phone">Phone Number</Label>
              <Input 
                id="phone" 
                placeholder="+1 (555) 000-0000" 
                value={profile.phone}
                onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="dob">Date of Birth</Label>
              <Input
                id="dob"
                type="date"
                value={profile.dateOfBirth}
                onChange={(e) => setProfile({ ...profile, dateOfBirth: e.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="emergency">Emergency Contact</Label>
              <Input
                id="emergency"
                placeholder="Name and phone number"
                value={profile.emergencyContact}
                onChange={(e) => setProfile({ ...profile, emergencyContact: e.target.value })}
              />
            </div>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-2">
              <Label htmlFor="allergies">Allergies</Label>
              <Textarea
                id="allergies"
                placeholder="Medication, food, or environmental allergies"
                className="min-h-[90px]"
                value={profile.allergies}
                onChange={(e) => setProfile({ ...profile, allergies: e.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="conditions">Chronic Conditions</Label>
              <Textarea
                id="conditions"
                placeholder="Asthma, diabetes, hypertension..."
                className="min-h-[90px]"
                value={profile.chronicConditions}
                onChange={(e) => setProfile({ ...profile, chronicConditions: e.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="medications">Current Medications</Label>
              <Textarea
                id="medications"
                placeholder="Medication names and dose if known"
                className="min-h-[90px]"
                value={profile.medications}
                onChange={(e) => setProfile({ ...profile, medications: e.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="surgeries">Prior Surgeries</Label>
              <Textarea
                id="surgeries"
                placeholder="Past procedures or hospitalizations"
                className="min-h-[90px]"
                value={profile.priorSurgeries}
                onChange={(e) => setProfile({ ...profile, priorSurgeries: e.target.value })}
              />
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="history">Recent Medical Note</Label>
            <Textarea
              id="history"
              placeholder="Anything the clinic should know before your next appointment"
              className="min-h-[100px]"
              value={profile.medicalHistory}
              onChange={(e) => setProfile({ ...profile, medicalHistory: e.target.value })}
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="notes">Additional Notes</Label>
            <Textarea
              id="notes"
              placeholder="Accessibility needs, preferred communication, or other notes"
              className="min-h-[90px]"
              value={profile.notes}
              onChange={(e) => setProfile({ ...profile, notes: e.target.value })}
            />
            <p className="text-xs text-muted-foreground">These details help prefill booking questions. Emergency symptoms should be handled by emergency services.</p>
          </div>
        </CardContent>
        <CardFooter className="flex justify-end pt-4 border-t border-muted/50">
          <Button type="submit" disabled={saving} className="gap-2">
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Save Changes
          </Button>
        </CardFooter>
      </form>
    </Card>
  );
}
